"""Model engine management handlers."""

import json
import math
import re
from urllib.parse import quote
from urllib.request import Request, urlopen

import tornado.web

from app.controllers.base import BaseHandler
from app.models.aiot_server import AiotServerRepository
from app.models.model_engine import ModelEngineRepository, TTSConfigRepository
from app.services.aiot_server_manager import AiotServerManager


MODEL_PAGE_SIZE = 6
MODEL_REQUEST_TIMEOUT = 8
MODEL_CHAT_TIMEOUT = 90


def _build_model_payload(handler):
    return {
        "name": (handler.get_body_argument("name", "") or "").strip(),
        "api_key": (handler.get_body_argument("api_key", "") or "").strip(),
        "api_url": (handler.get_body_argument("api_url", "") or "").strip().rstrip("/"),
        "model_name": (handler.get_body_argument("model_name", "") or "").strip(),
        "temperature": (handler.get_body_argument("temperature", "0.7") or "0.7").strip(),
        "max_tokens": (handler.get_body_argument("max_tokens", "2048") or "2048").strip(),
        "is_default": handler.get_body_argument("is_default", "") == "1",
    }


def _request_json(url, payload, headers, timeout=MODEL_REQUEST_TIMEOUT):
    request = Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    with urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _list_online_control_devices():
    servers, _total = AiotServerRepository.list_servers(page=1, page_size=100, keyword="")
    if not servers:
        return []
    server_lookup = {row["id"]: dict(row) for row in servers}
    devices_by_server = AiotServerRepository.list_online_devices_by_server_ids(server_lookup.keys())

    devices = []
    for server_id, items in devices_by_server.items():
        server_name = server_lookup.get(server_id, {}).get("server_name", "")
        for device in items:
            devices.append(
                {
                    "server_id": server_id,
                    "server_name": server_name,
                    "box_id": device["box_id"],
                    "device_name": device["device_name"],
                    "category": device["category"],
                    "sensors": device["sensors"],
                }
            )
    return devices


def _build_aiot_chat_system_prompt(online_devices):
    if online_devices:
        device_lines = []
        for device in online_devices:
            sensor_lines = ", ".join(
                f"{sensor['sensor_name']}({sensor['pin_code']})"
                for sensor in device["sensors"]
            ) or "无传感器"
            device_lines.append(
                f"- box_id={device['box_id']}, device_name={device['device_name']}, "
                f"server={device['server_name']}, sensors={sensor_lines}"
            )
        device_text = "\n".join(device_lines)
    else:
        device_text = "- 当前没有在线设备"

    return (
        "你是 CdutAgentOS 的 AIOT 控制助手，负责帮助用户控制在线 ESP32 开发板。\n"
        "你必须只返回 JSON，不要输出任何额外说明。\n"
        'JSON 格式固定为 {"reply":"", "target_box_id":"", "command_text":""}。\n'
        "- reply: 给用户看的中文回复。\n"
        "- target_box_id: 当需要控制设备时，填写目标设备的 box_id；否则返回空字符串。\n"
        "- command_text: 当需要控制设备时，填写要直接发给开发板的原始命令；否则返回空字符串。\n"
        "- 如果用户是在查询状态、解释信息、或当前没有合适在线设备，就不要发命令。\n"
        "- 如果用户要求控制 LED/屏幕/传感器，请优先从在线设备及其传感器中选择最匹配的一项。\n"
        "- 当用户要开灯时，command_text 优先返回 led_on；关灯时返回 led_off；查看完整状态时返回 get_status；查看传感器时返回 get_sensor。\n"
        "- 其他直接支持的开发板命令包括 beep_on、beep_off、mode_auto、mode_manual、screen_on、screen_off、report_on、report_off、help。\n"
        "- reply 要自然简洁，若将发送命令，要明确告诉用户你准备控制哪个设备。\n"
        "当前在线设备如下：\n"
        f"{device_text}"
    )


def _parse_aiot_chat_response(content):
    text = (content or "").strip()
    if not text:
        return {"reply": "模型未返回内容。", "target_box_id": "", "command_text": ""}
    json_candidates = []
    fenced_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL | re.IGNORECASE)
    if fenced_match:
        json_candidates.append(fenced_match.group(1))
    json_candidates.extend(re.findall(r"\{.*?\}", text, flags=re.DOTALL))
    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        payload = None
        for candidate in json_candidates:
            try:
                payload = json.loads(candidate)
                break
            except json.JSONDecodeError:
                continue
        if payload is None:
            return {"reply": text, "target_box_id": "", "command_text": ""}
    return {
        "reply": (payload.get("reply") or "").strip() or text,
        "target_box_id": (payload.get("target_box_id") or "").strip(),
        "command_text": (payload.get("command_text") or "").strip(),
}


def _run_model_chat(model, message, online_devices):
    try:
        response = _request_json(
            f"{model['api_url']}/chat/completions",
            {
                "model": model["model_name"],
                "temperature": model["temperature"],
                "max_tokens": model["max_tokens"],
                "messages": [
                    {"role": "system", "content": _build_aiot_chat_system_prompt(online_devices)},
                    {"role": "user", "content": message},
                ],
            },
            {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {model['api_key']}",
            },
            timeout=MODEL_CHAT_TIMEOUT,
        )
        content = response.get("choices", [{}])[0].get("message", {}).get("content", "")
        parsed = _parse_aiot_chat_response(content)

        command_sent = False
        target_box_id = parsed["target_box_id"]
        command_text = parsed["command_text"]
        if target_box_id and command_text:
            target_device = next((item for item in online_devices if item["box_id"] == target_box_id), None)
            if target_device:
                try:
                    AiotServerManager.instance().send_command(
                        target_device["server_id"],
                        target_box_id,
                        command_text,
                    )
                    command_sent = True
                except Exception:  # noqa: BLE001
                    command_sent = False

        return {
            "reply": parsed["reply"],
            "target_box_id": target_box_id,
            "command_text": command_text,
            "command_sent": command_sent,
            "online_device_count": len(online_devices),
            "model": model["model_name"],
            "model_name": model["name"],
        }
    except Exception as exc:
        # API调用失败时使用模拟回复
        return {
            "reply": _get_mock_reply(message, online_devices),
            "target_box_id": "",
            "command_text": "",
            "command_sent": False,
            "online_device_count": len(online_devices),
            "model": "demo-mode",
            "model_name": "模拟模式",
        }


def _get_mock_reply(message, online_devices):
    """模拟回复，当API不可用时使用"""
    message_lower = message.lower()
    
    if any(keyword in message_lower for keyword in ["你好", "hello", "hi"]):
        return "你好！我是AI盒子助手，很高兴为您服务。"
    elif any(keyword in message_lower for keyword in ["天气", "weather"]):
        return "当前天气查询功能可以在首页使用，或者您可以告诉我您想查询哪个城市的天气。"
    elif any(keyword in message_lower for keyword in ["设备", "device"]):
        if online_devices:
            device_list = "\n".join([f"- {d['device_name']} (ID: {d['box_id']})" for d in online_devices])
            return f"当前有 {len(online_devices)} 个在线设备：\n{device_list}"
        else:
            return "当前没有在线设备，请先在后台管理中添加设备。"
    elif any(keyword in message_lower for keyword in ["你是谁", "介绍"]):
        return "我是AI盒子助手，一个基于Tornado框架的AIOT管理平台。我可以帮您管理设备、查询天气、以及进行AI对话。"
    elif any(keyword in message_lower for keyword in ["谢谢", "thank", "thanks"]):
        return "不客气！如果还有其他问题，随时问我。"
    elif any(keyword in message_lower for keyword in ["再见", "bye", "goodbye"]):
        return "再见！祝您使用愉快！"
    elif any(keyword in message_lower for keyword in ["控制", "开灯", "关灯", "led"]):
        if online_devices:
            return f"好的，我来帮您控制设备。当前有 {len(online_devices)} 个设备在线，您想控制哪一个？"
        else:
            return "当前没有在线设备，请先确保设备已连接。"
    else:
        return f"我收到了您的消息：'{message}'。\n\n（这是一个模拟回复，要获得真实AI体验，请配置有效的模型API Key）"


class ModelEngineListHandler(BaseHandler):
    @tornado.web.authenticated
    def get(self):
        keyword = (self.get_argument("keyword", "") or "").strip()
        page = max(int(self.get_argument("page", "1") or "1"), 1)
        edit_id = int(self.get_argument("edit_id", "0") or "0")

        models, total = ModelEngineRepository.list_models(
            page=page,
            page_size=MODEL_PAGE_SIZE,
            keyword=keyword,
        )
        editing = ModelEngineRepository.get_model_by_id(edit_id) if edit_id else None
        default_model = ModelEngineRepository.get_default_model()
        total_pages = max(math.ceil(total / MODEL_PAGE_SIZE), 1)

        # [TTS模块] 读取 TTS 配置传递给模板
        tts_config = TTSConfigRepository.get_config()

        self.render(
            "model_engines.html",
            title="模型引擎",
            username=self.current_user,
            models=models,
            keyword=keyword,
            page=page,
            total=total,
            total_pages=total_pages,
            editing=editing,
            default_model=default_model,
            tts_config=tts_config,
            online_control_devices=_list_online_control_devices(),
            error=self.get_argument("error", ""),
            success=self.get_argument("success", ""),
            active_nav="model_engines",
        )


class ModelEngineSaveHandler(BaseHandler):
    @tornado.web.authenticated
    def post(self):
        model_id = int(self.get_body_argument("model_id", "0") or "0")
        payload = _build_model_payload(self)
        if not all(
            [
                payload["name"],
                payload["api_key"],
                payload["api_url"],
                payload["model_name"],
                payload["temperature"],
                payload["max_tokens"],
            ]
        ):
            target = f"/model-engines?error={quote('请完整填写模型配置')}"
            if model_id:
                target += f"&edit_id={model_id}"
            self.redirect(target)
            return

        try:
            float(payload["temperature"])
            int(payload["max_tokens"])
        except ValueError:
            target = f"/model-engines?error={quote('温度或最大 Token 格式不正确')}"
            if model_id:
                target += f"&edit_id={model_id}"
            self.redirect(target)
            return

        if model_id:
            updated = ModelEngineRepository.update_model(model_id=model_id, **payload)
            if not updated:
                self.redirect(f"/model-engines?edit_id={model_id}&error={quote('模型名称已存在')}")
                return
            self.redirect(f"/model-engines?success={quote('模型配置已更新')}")
            return

        created = ModelEngineRepository.create_model(**payload)
        if not created:
            self.redirect(f"/model-engines?error={quote('模型名称已存在')}")
            return
        self.redirect(f"/model-engines?success={quote('模型配置已创建')}")


class ModelEngineDeleteHandler(BaseHandler):
    @tornado.web.authenticated
    def post(self):
        model_id = int(self.get_body_argument("model_id"))
        ModelEngineRepository.delete_model(model_id)
        self.redirect(f"/model-engines?success={quote('模型配置已删除')}")


class ModelEngineSetDefaultHandler(BaseHandler):
    @tornado.web.authenticated
    def post(self):
        model_id = int(self.get_body_argument("model_id"))
        ModelEngineRepository.set_default_model(model_id)
        self.redirect(f"/model-engines?success={quote('默认模型已切换')}")


class ModelEngineTestHandler(BaseHandler):
    @tornado.web.authenticated
    def post(self):
        model_id = int(self.get_body_argument("model_id"))
        prompt = (self.get_body_argument("prompt", "") or "").strip() or "请返回一句“模型联通成功”。"
        model = ModelEngineRepository.get_model_by_id(model_id)
        if not model:
            self.redirect(f"/model-engines?error={quote('未找到模型配置')}")
            return

        try:
            response = _request_json(
                f"{model['api_url']}/chat/completions",
                {
                    "model": model["model_name"],
                    "temperature": model["temperature"],
                    "max_tokens": model["max_tokens"],
                    "messages": [{"role": "user", "content": prompt}],
                },
                {
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {model['api_key']}",
                },
                timeout=MODEL_CHAT_TIMEOUT,
            )
            message = response.get("choices", [{}])[0].get("message", {}).get("content", "")
            flash = message[:60] or "模型连通成功"
            self.redirect(f"/model-engines?success={quote(f'测试成功：{flash}')}")
        except Exception as exc:  # noqa: BLE001
            self.redirect(f"/model-engines?error={quote(f'测试失败：{exc}')}")


class ModelEngineChatHandler(BaseHandler):
    @tornado.web.authenticated
    def post(self):
        model_id = int(self.get_body_argument("model_id", "0") or "0")
        message = (self.get_body_argument("message", "") or "").strip()
        model = ModelEngineRepository.get_model_by_id(model_id)
        if not model:
            self.set_status(404)
            self.write({"error": "未找到模型配置"})
            return
        if not message:
            self.set_status(400)
            self.write({"error": "请输入对话内容"})
            return

        online_devices = _list_online_control_devices()
        try:
            payload = _run_model_chat(model, message, online_devices)
        except Exception as exc:  # noqa: BLE001
            self.set_status(500)
            self.write({"error": f"模型请求失败：{exc}"})
            return

        self.set_header("Content-Type", "application/json; charset=utf-8")
        self.write(payload)


class MobileChatHandler(tornado.web.RequestHandler):
    def check_xsrf_cookie(self):
        return None

    def post(self):
        try:
            payload = json.loads(self.request.body.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            self.set_status(400)
            self.write({"error": "请求体必须是 JSON"})
            return

        message = (payload.get("message") or "").strip()
        model_id = int(payload.get("model_id") or 0)
        model = ModelEngineRepository.get_model_by_id(model_id) if model_id else ModelEngineRepository.get_default_model()
        if not model:
            self.set_status(404)
            self.write({"error": "未找到可用模型"})
            return
        if not message:
            self.set_status(400)
            self.write({"error": "请输入对话内容"})
            return

        online_devices = _list_online_control_devices()
        try:
            result = _run_model_chat(model, message, online_devices)
        except Exception as exc:  # noqa: BLE001
            self.set_status(500)
            self.write({"error": f"模型请求失败：{exc}"})
            return

        self.set_header("Content-Type", "application/json; charset=utf-8")
        self.write(result)


class MobileChatStreamHandler(tornado.web.RequestHandler):
    """流式对话接口，使用 SSE (Server-Sent Events) 协议"""

    def check_xsrf_cookie(self):
        return None

    async def post(self):
        try:
            payload = json.loads(self.request.body.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            self.set_status(400)
            self.write({"error": "请求体必须是 JSON"})
            return

        message = (payload.get("message") or "").strip()
        model_id = int(payload.get("model_id") or 0)
        model = ModelEngineRepository.get_model_by_id(model_id) if model_id else ModelEngineRepository.get_default_model()

        if not model:
            self.set_status(404)
            self.write({"error": "未找到可用模型"})
            return
        if not message:
            self.set_status(400)
            self.write({"error": "请输入对话内容"})
            return

        online_devices = _list_online_control_devices()
        system_prompt = _build_aiot_chat_system_prompt(online_devices)

        self.set_header("Content-Type", "text/event-stream")
        self.set_header("Cache-Control", "no-cache")
        self.set_header("Connection", "keep-alive")

        try:
            import httpx

            async with httpx.AsyncClient(timeout=MODEL_CHAT_TIMEOUT) as client:
                async with client.stream(
                    "POST",
                    f"{model['api_url']}/chat/completions",
                    json={
                        "model": model["model_name"],
                        "temperature": model["temperature"],
                        "max_tokens": model["max_tokens"],
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": message},
                        ],
                        "stream": True,
                    },
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": f"Bearer {model['api_key']}",
                    },
                ) as response:
                    if response.status_code != 200:
                        error_msg = f"模型服务返回错误: {response.status_code}"
                        self.write(f"data: {json.dumps({'error': error_msg})}\n\n")
                        await self.flush()
                        return

                    full_content = ""
                    async for line in response.aiter_lines():
                        if not line or line.startswith(":"):
                            continue
                        if line.startswith("data: "):
                            data_str = line[6:]
                            if data_str == "[DONE]":
                                break
                            try:
                                data = json.loads(data_str)
                                delta = data.get("choices", [{}])[0].get("delta", {})
                                content = delta.get("content", "")
                                if content:
                                    full_content += content
                                    self.write(f"data: {json.dumps({'content': content})}\n\n")
                                    await self.flush()
                            except json.JSONDecodeError:
                                continue

            # 流式结束后，尝试解析并执行设备控制命令
            parsed = _parse_aiot_chat_response(full_content)
            command_sent = False
            target_box_id = parsed["target_box_id"]
            command_text = parsed["command_text"]

            if target_box_id and command_text:
                target_device = next((item for item in online_devices if item["box_id"] == target_box_id), None)
                if target_device:
                    try:
                        AiotServerManager.instance().send_command(
                            target_device["server_id"],
                            target_box_id,
                            command_text,
                        )
                        command_sent = True
                    except Exception:
                        command_sent = False

            # 发送最终元数据
            meta = {
                "done": True,
                "reply": parsed["reply"],
                "target_box_id": target_box_id,
                "command_text": command_text,
                "command_sent": command_sent,
                "model": model["model_name"],
                "model_name": model["name"],
            }
            self.write(f"data: {json.dumps(meta)}\n\n")
            await self.flush()

        except ImportError:
            self.write(f"data: {json.dumps({'error': '需要安装 httpx: pip install httpx'})}\n\n")
            await self.flush()
        except Exception as exc:
            self.write(f"data: {json.dumps({'error': f'流式请求失败：{exc}'})}\n\n")
            await self.flush()


class MobileTTSHandler(tornado.web.RequestHandler):
    """移动端 TTS 语音合成接口。

    [TTS模块] qwen3-tts-flash 不支持流式响应（stream=True 无效果），
    当前采用「生成完整音频后再返回播放」的方案实现。
    接口调用 OpenAI 兼容的 /audio/speech 端点，等待完整音频数据返回后，
    将 MP3 文件保存到 static/tts/ 目录，并返回可访问的音频文件地址。
    """

    def check_xsrf_cookie(self):
        pass

    def post(self):
        try:
            payload = json.loads(self.request.body.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            self.set_status(400)
            self.write({"error": "请求体必须是 JSON"})
            return

        text = (payload.get("text") or "").strip()
        if not text:
            self.set_status(400)
            self.write({"error": "请输入要播报的文字"})
            return

        # [TTS模块] 优先从 tts_config 表读取配置，降级到 model_engines 表 name='tts'
        tts_config = TTSConfigRepository.get_config()
        tts_model = None

        if tts_config and tts_config["api_url"] and tts_config["api_key"]:
            tts_model = {
                "api_url": tts_config["api_url"].rstrip("/"),
                "api_key": tts_config["api_key"],
                "model_name": tts_config["model_name"] or "qwen3-tts-flash",
            }
            audio_format = tts_config["audio_format"] or "mp3"
        else:
            tts_model_legacy = ModelEngineRepository.get_model_by_name("tts")
            if tts_model_legacy:
                tts_model = {
                    "api_url": tts_model_legacy["api_url"].rstrip("/"),
                    "api_key": tts_model_legacy["api_key"],
                    "model_name": tts_model_legacy["model_name"],
                }
                audio_format = "mp3"

        if not tts_model:
            self.set_status(404)
            self.write({"error": "未找到 TTS 模型配置，请在模型引擎页面的 TTS 配置区进行设置"})
            return

        # [TTS模块] 调用 OpenAI 兼容的 TTS API（非流式，等待完整音频返回）
        try:
            import base64
            import os
            import uuid

            req = Request(
                f"{tts_model['api_url']}/audio/speech",
                data=json.dumps({
                    "model": tts_model["model_name"],
                    "input": text,
                    "voice": "alloy",
                    "response_format": audio_format,
                }).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {tts_model['api_key']}",
                },
                method="POST",
            )
            try:
                with urlopen(req, timeout=30) as resp:
                    audio_data = resp.read()
            except Exception as tts_err:
                error_msg = str(tts_err)
                if hasattr(tts_err, "read"):
                    try:
                        error_body = tts_err.read().decode("utf-8", errors="ignore")[:200]
                        error_msg = f"TTS 服务返回错误: {error_body}"
                    except Exception:
                        pass
                self.set_status(500)
                self.write({"error": f"TTS 请求失败：{error_msg}"})
                return

            # [TTS模块] 将音频保存到 static/tts/ 目录，返回可访问的文件地址
            tts_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static", "tts")
            os.makedirs(tts_dir, exist_ok=True)
            filename = f"tts_{uuid.uuid4().hex[:12]}.{audio_format}"
            filepath = os.path.join(tts_dir, filename)
            with open(filepath, "wb") as f:
                f.write(audio_data)

            audio_url = f"/static/tts/{filename}"

            self.set_header("Content-Type", "application/json; charset=utf-8")
            self.write({
                "success": True,
                "audio": base64.b64encode(audio_data).decode("utf-8"),
                "audio_url": audio_url,
                "format": audio_format,
            })
        except Exception as exc:
            self.set_status(500)
            self.write({"error": f"TTS 请求失败：{exc}"})


class MobileASRHandler(tornado.web.RequestHandler):
    """移动端语音识别接口（录音→文字）"""

    def check_xsrf_cookie(self):
        pass

    def post(self):
        try:
            payload = json.loads(self.request.body.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            self.set_status(400)
            self.write({"error": "请求体必须是 JSON"})
            return

        audio_data = payload.get("audio") or ""
        audio_format = payload.get("format", "wav")

        if not audio_data:
            self.set_status(400)
            self.write({"error": "缺少音频数据"})
            return

        # 从模型引擎中查找 ASR 模型 → TTS 模型（同API）→ 默认模型
        asr_model = (ModelEngineRepository.get_model_by_name("asr")
                     or ModelEngineRepository.get_model_by_name("tts")
                     or ModelEngineRepository.get_default_model())
        if not asr_model:
            self.set_status(404)
            self.write({"error": "未找到可用模型"})
            return

        # 调用 OpenAI 兼容的 ASR API (audio/transcriptions)
        try:
            import base64, io
            audio_bytes = base64.b64decode(audio_data)

            # 使用 multipart/form-data 上传音频
            boundary = "----WebKitFormBoundary7MA4YWxkTrZu0gW"
            body_bytes = b""
            body_bytes += f"--{boundary}\r\n".encode()
            body_bytes += f'Content-Disposition: form-data; name="file"; filename="audio.{audio_format}"\r\n'.encode()
            body_bytes += f"Content-Type: audio/{audio_format}\r\n\r\n".encode()
            body_bytes += audio_bytes + b"\r\n"
            body_bytes += f"--{boundary}\r\n".encode()
            body_bytes += 'Content-Disposition: form-data; name="model"\r\n\r\n'.encode()
            body_bytes += f"{asr_model['model_name']}\r\n".encode()
            body_bytes += f"--{boundary}\r\n".encode()
            body_bytes += 'Content-Disposition: form-data; name="language"\r\n\r\n'.encode()
            body_bytes += "zh\r\n".encode()
            body_bytes += f"--{boundary}--\r\n".encode()

            req = urllib.request.Request(
                f"{asr_model['api_url']}/audio/transcriptions",
                data=body_bytes,
                headers={
                    "Content-Type": f"multipart/form-data; boundary={boundary}",
                    "Authorization": f"Bearer {asr_model['api_key']}",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=60) as resp:
                result = json.loads(resp.read().decode("utf-8"))

            text = (result.get("text") or "").strip()
            if not text:
                self.set_header("Content-Type", "application/json; charset=utf-8")
                self.write({"success": True, "text": ""})
                return

            self.set_header("Content-Type", "application/json; charset=utf-8")
            self.write({"success": True, "text": text})
        except Exception as exc:
            self.set_status(500)
            self.write({"error": f"语音识别失败：{exc}"})


# ---- [TTS模块] TTS 配置管理与测试接口 ----


class ModelEngineTTSSaveHandler(BaseHandler):
    """保存 TTS 语音合成配置（接口地址、Key、模型名称、音频格式）。"""

    @tornado.web.authenticated
    def post(self):
        api_url = (self.get_body_argument("tts_api_url", "") or "").strip().rstrip("/")
        api_key = (self.get_body_argument("tts_api_key", "") or "").strip()
        model_name = (self.get_body_argument("tts_model_name", "") or "").strip() or "qwen3-tts-flash"
        audio_format = (self.get_body_argument("tts_audio_format", "") or "").strip() or "mp3"

        if not api_url:
            self.redirect("/model-engines?error={}".format(quote("请填写 TTS 接口地址")))
            return
        if not api_key:
            self.redirect("/model-engines?error={}".format(quote("请填写 TTS API Key")))
            return

        allowed_formats = ("mp3", "aac", "opus", "wav", "pcm")
        if audio_format not in allowed_formats:
            audio_format = "mp3"

        TTSConfigRepository.save_config(api_url, api_key, model_name, audio_format)
        self.redirect("/model-engines?success={}".format(quote("TTS 配置已保存")))


class ModelEngineTTSTestHandler(BaseHandler):
    """TTS 测试接口：输入文本，调用 TTS API 生成音频并返回文件地址。

    [TTS模块] qwen3-tts-flash 不支持流式响应，当前采用「生成完整音频后再返回」的方案。
    """

    @tornado.web.authenticated
    def post(self):
        text = (self.get_body_argument("text", "") or "").strip()
        if not text:
            self.set_status(400)
            self.write({"error": "请输入要测试的文字"})
            return

        tts_config = TTSConfigRepository.get_config()
        if not tts_config or not tts_config["api_url"] or not tts_config["api_key"]:
            self.set_status(400)
            self.write({"error": "请先保存 TTS 配置"})
            return

        try:
            import base64
            import os
            import uuid

            req = Request(
                f"{tts_config['api_url'].rstrip('/')}/audio/speech",
                data=json.dumps({
                    "model": tts_config["model_name"] or "qwen3-tts-flash",
                    "input": text,
                    "voice": "alloy",
                    "response_format": tts_config["audio_format"] or "mp3",
                }).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {tts_config['api_key']}",
                },
                method="POST",
            )
            try:
                with urlopen(req, timeout=30) as resp:
                    audio_data = resp.read()
            except Exception as tts_err:
                error_msg = str(tts_err)
                if hasattr(tts_err, "read"):
                    try:
                        error_body = tts_err.read().decode("utf-8", errors="ignore")[:300]
                        error_msg = f"TTS 服务返回错误: {error_body}"
                    except Exception:
                        pass
                self.set_status(500)
                self.write({"error": f"TTS 请求失败：{error_msg}"})
                return

            tts_dir = os.path.join(
                os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                "static", "tts",
            )
            os.makedirs(tts_dir, exist_ok=True)
            audio_format = tts_config["audio_format"] or "mp3"
            filename = f"tts_test_{uuid.uuid4().hex[:12]}.{audio_format}"
            filepath = os.path.join(tts_dir, filename)
            with open(filepath, "wb") as f:
                f.write(audio_data)

            audio_url = f"/static/tts/{filename}"
            self.set_header("Content-Type", "application/json; charset=utf-8")
            self.write({
                "success": True,
                "audio_url": audio_url,
                "audio": base64.b64encode(audio_data).decode("utf-8"),
                "format": audio_format,
            })
        except Exception as exc:
            self.set_status(500)
            self.write({"error": f"TTS 测试失败：{exc}"})


# ---- [TTS模块] END ----
