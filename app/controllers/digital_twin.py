"""数字孪生控制器。"""

import json

from app.controllers.base import BaseHandler
from app.models.device import DeviceRepository


class DigitalTwinHandler(BaseHandler):
    """数字孪生页面处理器。"""

    def get(self):
        devices, _ = DeviceRepository.list_devices(1, 100, "")
        device_list = []
        for row in devices:
            device_list.append({
                "id": row["id"],
                "box_id": row["box_id"],
                "device_name": row["device_name"],
                "category": row["category"],
                "status_summary": row["status_summary"] or "",
                "online_status": row["online_status"],
                "sensor_summary": row["sensor_summary"] or "",
                "raw_status_text": row["raw_status_text"] or "",
            })
        self.render(
            "digital_twin.html",
            title="数字孪生",
            username=self.current_user,
            devices=device_list,
            devices_json=json.dumps(device_list),
            active_nav="digital_twin",
            success=self.get_argument("success", ""),
            error=self.get_argument("error", ""),
        )


class DigitalTwinDeviceStatusHandler(BaseHandler):
    """获取设备实时状态。"""

    def get(self):
        devices, _ = DeviceRepository.list_devices(1, 100, "")
        device_list = []
        for row in devices:
            device_list.append({
                "id": row["id"],
                "box_id": row["box_id"],
                "device_name": row["device_name"],
                "category": row["category"],
                "status_summary": row["status_summary"] or "",
                "online_status": row["online_status"],
                "sensor_summary": row["sensor_summary"] or "",
                "raw_status_text": row["raw_status_text"] or "",
            })
        self.set_header("Content-Type", "application/json; charset=utf-8")
        self.write({"devices": device_list})