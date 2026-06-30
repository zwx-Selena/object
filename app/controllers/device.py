"""Device management handlers."""

from datetime import datetime, timedelta
import math
from urllib.parse import quote

import tornado.web

from app.controllers.base import BaseHandler
from app.models.data_report import DataReportRepository
from app.models.device import DeviceRepository
from app.services.aiot_server_manager import AiotServerManager


DEVICE_PAGE_SIZE = 6
CHINA_TIME_OFFSET = timedelta(hours=8)


def _format_device_timestamp(timestamp):
    text = (timestamp or "").strip()
    if not text:
        return ""
    try:
        utc_time = datetime.strptime(text, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return text
    return (utc_time + CHINA_TIME_OFFSET).strftime("%Y-%m-%d %H:%M:%S")


def _build_sensor_rows(sensor_names, pin_codes, pin_remarks):
    sensors = []
    for sensor_name, pin_code, pin_remark in zip(sensor_names, pin_codes, pin_remarks):
        sensor_name = (sensor_name or "").strip()
        pin_code = (pin_code or "").strip()
        pin_remark = (pin_remark or "").strip()
        if not sensor_name and not pin_code and not pin_remark:
            continue
        sensors.append(
            {
                "sensor_name": sensor_name,
                "pin_code": pin_code,
                "pin_remark": pin_remark,
            }
        )
    return sensors


class DeviceListHandler(BaseHandler):
    @tornado.web.authenticated
    def get(self):
        keyword = (self.get_argument("keyword", "") or "").strip()
        page = max(int(self.get_argument("page", "1") or "1"), 1)
        edit_id = int(self.get_argument("edit_id", "0") or "0")

        devices, total = DeviceRepository.list_devices(page=page, page_size=DEVICE_PAGE_SIZE, keyword=keyword)
        devices = [dict(row) for row in devices]
        for row in devices:
            row["last_seen_at"] = _format_device_timestamp(row.get("last_seen_at", ""))
        editing = DeviceRepository.get_device_detail(edit_id) if edit_id else None
        total_pages = max(math.ceil(total / DEVICE_PAGE_SIZE), 1)

        self.render(
            "devices.html",
            title="设备管理",
            username=self.current_user,
            devices=devices,
            keyword=keyword,
            page=page,
            total=total,
            total_pages=total_pages,
            editing=editing,
            error=self.get_argument("error", ""),
            success=self.get_argument("success", ""),
            active_nav="devices",
        )


class DeviceSaveHandler(BaseHandler):
    @tornado.web.authenticated
    def post(self):
        device_id = int(self.get_body_argument("device_id", "0") or "0")
        form_data = {
            "box_id": (self.get_body_argument("box_id", "") or "").strip(),
            "esp32_ip": (self.get_body_argument("esp32_ip", "") or "").strip(),
            "manage_url": (self.get_body_argument("manage_url", "") or "").strip(),
            "device_name": (self.get_body_argument("device_name", "") or "").strip(),
            "category": (self.get_body_argument("category", "") or "").strip(),
            "remark": (self.get_body_argument("remark", "") or "").strip(),
        }
        sensors = _build_sensor_rows(
            self.get_body_arguments("sensor_name"),
            self.get_body_arguments("pin_code"),
            self.get_body_arguments("pin_remark"),
        )
        if not all(form_data.values()):
            target = f"/devices?error={quote('请完整填写设备信息')}"
            if device_id:
                target += f"&edit_id={device_id}"
            self.redirect(target)
            return

        if device_id:
            updated = DeviceRepository.update_device(
                device_id=device_id,
                box_id=form_data["box_id"],
                esp32_ip=form_data["esp32_ip"],
                manage_url=form_data["manage_url"],
                device_name=form_data["device_name"],
                category=form_data["category"],
                sensors=sensors,
                remark=form_data["remark"],
            )
            if not updated:
                self.redirect(f"/devices?edit_id={device_id}&error={quote('设备唯一编码已存在')}")
                return
            DataReportRepository.record_event(
                "user_action",
                "update_device",
                f"updated device {form_data['box_id']}",
                actor_name=self.current_user,
                box_id=form_data["box_id"],
                device_name=form_data["device_name"],
            )
            self.redirect(f"/devices?success={quote('设备更新成功')}")
            return

        created = DeviceRepository.create_device(
            box_id=form_data["box_id"],
            esp32_ip=form_data["esp32_ip"],
            manage_url=form_data["manage_url"],
            device_name=form_data["device_name"],
            category=form_data["category"],
            sensors=sensors,
            remark=form_data["remark"],
        )
        if not created:
            self.redirect(f"/devices?error={quote('设备唯一编码已存在')}")
            return
        DataReportRepository.record_event(
            "user_action",
            "create_device",
            f"created device {form_data['box_id']}",
            actor_name=self.current_user,
            box_id=form_data["box_id"],
            device_name=form_data["device_name"],
        )
        self.redirect(f"/devices?success={quote('设备创建成功')}")


class DeviceDeleteHandler(BaseHandler):
    @tornado.web.authenticated
    def post(self):
        device_id = int(self.get_body_argument("device_id"))
        detail = DeviceRepository.get_device_detail(device_id)
        DeviceRepository.delete_device(device_id)
        if detail:
            DataReportRepository.record_event(
                "user_action",
                "delete_device",
                f"deleted device {detail['device']['box_id']}",
                actor_name=self.current_user,
                box_id=detail['device']['box_id'],
                device_name=detail['device']['device_name'],
            )
        self.redirect(f"/devices?success={quote('设备删除成功')}")


class MobileDeviceListHandler(tornado.web.RequestHandler):
    """移动端设备列表接口"""

    def get(self):
        try:
            devices, _total = DeviceRepository.list_devices(page=1, page_size=100, keyword="")
            device_list = []
            for row in devices:
                device_dict = dict(row)
                device_dict["last_seen_at"] = _format_device_timestamp(device_dict.get("last_seen_at", ""))
                device_list.append(device_dict)
            self.set_header("Content-Type", "application/json; charset=utf-8")
            self.write({"success": True, "devices": device_list})
        except Exception as exc:  # noqa: BLE001
            self.set_status(500)
            self.write({"success": False, "error": f"获取设备列表失败: {exc}"})

class MobileDeviceCommandHandler(tornado.web.RequestHandler):
    """移动端设备命令接口"""

    def check_xsrf_cookie(self):
        """移动端 API 不依赖 cookie，跳过 XSRF 校验"""
        pass

    def post(self):
        try:
            import json
            body = json.loads(self.request.body) if self.request.body else {}
            device_id = (body.get("device_id") or "").strip()
            command = (body.get("command") or "").strip()

            if not device_id or not command:
                self.set_header("Content-Type", "application/json; charset=utf-8")
                self.write({"success": False, "error": "参数不完整"})
                return

            # 获取设备信息
            device = DeviceRepository.get_device_by_box_id(device_id)
            if not device:
                self.set_header("Content-Type", "application/json; charset=utf-8")
                self.write({"success": False, "error": "设备不存在"})
                return

            # 尝试发送命令
            try:
                server_id = device["aiot_server_id"]
                if server_id:
                    AiotServerManager.instance().send_command(server_id, device_id, command)
                    dev_name = device["device_name"] or device_id
                    result = f"命令 '{command}' 已发送到设备 {dev_name}"
                else:
                    result = f"设备未连接到服务器，模拟处理命令: {command}"

                DataReportRepository.record_event(
                    "user_action",
                    "send_device_command",
                    f"sent command to {device_id}",
                    box_id=device_id,
                    device_name=device["device_name"] or "",
                )

                self.set_header("Content-Type", "application/json; charset=utf-8")
                self.write({
                    "success": True,
                    "result": result
                })
            except (LookupError, ValueError, OSError) as cmd_exc:
                self.set_header("Content-Type", "application/json; charset=utf-8")
                err_msg = str(cmd_exc).strip() or "设备离线或服务未运行"
                self.write({
                    "success": False,
                    "error": f"设备离线，命令 '{command}' 发送失败（{err_msg}）"
                })
        except Exception as exc:  # noqa: BLE001
            self.set_status(500)
            self.write({"success": False, "error": f"发送命令失败: {exc}"})
