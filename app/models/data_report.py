"""Data report repository for unified device activity history."""

from app.models.db import get_connection


class DataReportRepository:
    @staticmethod
    def record_event(
        event_type,
        action_name,
        detail_text="",
        *,
        actor_name="",
        box_id="",
        device_name="",
        server_id=None,
    ):
        with get_connection() as conn:
            conn.execute(
                """
                INSERT INTO device_event_logs (
                    event_type,
                    actor_name,
                    box_id,
                    device_name,
                    action_name,
                    detail_text,
                    server_id
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    (event_type or "").strip(),
                    (actor_name or "").strip(),
                    (box_id or "").strip(),
                    (device_name or "").strip(),
                    (action_name or "").strip(),
                    (detail_text or "").strip()[:500],
                    server_id,
                ),
            )

    @staticmethod
    def list_recent_events(limit=20):
        with get_connection() as conn:
            return conn.execute(
                """
                SELECT
                    id,
                    event_type,
                    actor_name,
                    box_id,
                    device_name,
                    action_name,
                    detail_text,
                    server_id,
                    created_at
                FROM device_event_logs
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()

    @staticmethod
    def build_summary():
        with get_connection() as conn:
            row = conn.execute(
                """
                SELECT
                    COUNT(*) AS total_count,
                    SUM(CASE WHEN event_type = 'device_report' THEN 1 ELSE 0 END) AS device_report_count,
                    SUM(CASE WHEN event_type = 'user_action' THEN 1 ELSE 0 END) AS user_action_count,
                    SUM(CASE WHEN date(created_at) = date('now') THEN 1 ELSE 0 END) AS today_count
                FROM device_event_logs
                """
            ).fetchone()
            active_devices = conn.execute(
                """
                SELECT COUNT(DISTINCT box_id) AS total
                FROM device_event_logs
                WHERE box_id != ''
                  AND created_at >= datetime('now', '-1 day')
                """
            ).fetchone()["total"]
        return {
            "total_count": row["total_count"] or 0,
            "device_report_count": row["device_report_count"] or 0,
            "user_action_count": row["user_action_count"] or 0,
            "today_count": row["today_count"] or 0,
            "active_device_count": active_devices or 0,
        }

    @staticmethod
    def build_daily_trend(days=7):
        with get_connection() as conn:
            rows = conn.execute(
                """
                WITH RECURSIVE day_series(day_index, day_label) AS (
                    SELECT 0, date('now', ?)
                    UNION ALL
                    SELECT day_index + 1, date(day_label, '+1 day')
                    FROM day_series
                    WHERE day_index < ?
                )
                SELECT
                    day_label,
                    COALESCE(SUM(CASE WHEN logs.event_type = 'device_report' THEN 1 ELSE 0 END), 0) AS device_report_count,
                    COALESCE(SUM(CASE WHEN logs.event_type = 'user_action' THEN 1 ELSE 0 END), 0) AS user_action_count
                FROM day_series
                LEFT JOIN device_event_logs logs ON date(logs.created_at) = day_series.day_label
                GROUP BY day_label
                ORDER BY day_label ASC
                """,
                (f"-{days - 1} day", days - 1),
            ).fetchall()
        return [dict(row) for row in rows]

    @staticmethod
    def build_source_breakdown():
        with get_connection() as conn:
            rows = conn.execute(
                """
                SELECT event_type, COUNT(*) AS total
                FROM device_event_logs
                GROUP BY event_type
                ORDER BY total DESC, event_type ASC
                """
            ).fetchall()
        return [dict(row) for row in rows]

    @staticmethod
    def build_server_stats():
        """AIOT服务器统计：总数、在线数、历史消息数量。"""
        with get_connection() as conn:
            server_stats = conn.execute(
                """
                SELECT
                    COUNT(*) AS total_count,
                    SUM(CASE WHEN is_running = 1 THEN 1 ELSE 0 END) AS online_count,
                    SUM(CASE WHEN is_enabled = 1 THEN 1 ELSE 0 END) AS enabled_count
                FROM aiot_servers
                """
            ).fetchone()
            message_count = conn.execute(
                """
                SELECT COUNT(*) AS total_messages
                FROM aiot_server_messages
                """
            ).fetchone()
        return {
            "server_total": server_stats["total_count"] or 0,
            "server_online": server_stats["online_count"] or 0,
            "server_enabled": server_stats["enabled_count"] or 0,
            "server_messages": message_count["total_messages"] or 0,
        }

    @staticmethod
    def build_device_stats():
        """设备统计：总数、在线数。"""
        with get_connection() as conn:
            device_stats = conn.execute(
                """
                SELECT
                    COUNT(*) AS total_count,
                    SUM(CASE WHEN online_status = 1 THEN 1 ELSE 0 END) AS online_count
                FROM devices
                """
            ).fetchone()
        return {
            "device_total": device_stats["total_count"] or 0,
            "device_online": device_stats["online_count"] or 0,
        }

    @staticmethod
    def build_event_type_distribution():
        """事件类型分布统计。"""
        with get_connection() as conn:
            rows = conn.execute(
                """
                SELECT
                    event_type,
                    COUNT(*) AS total,
                    SUM(CASE WHEN date(created_at) = date('now') THEN 1 ELSE 0 END) AS today_count
                FROM device_event_logs
                GROUP BY event_type
                ORDER BY total DESC, event_type ASC
                """
            ).fetchall()
        return [dict(row) for row in rows]

    @staticmethod
    def build_device_activity_ranking(limit=10):
        """设备活跃排行榜：按事件数量排序。"""
        with get_connection() as conn:
            rows = conn.execute(
                """
                SELECT
                    box_id,
                    device_name,
                    COUNT(*) AS event_count,
                    MAX(created_at) AS last_event_time
                FROM device_event_logs
                WHERE box_id != ''
                GROUP BY box_id, device_name
                ORDER BY event_count DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    @staticmethod
    def build_hourly_distribution(hours=24):
        """最近24小时事件分布。"""
        with get_connection() as conn:
            rows = conn.execute(
                """
                WITH RECURSIVE hour_series(hour_index, hour_label) AS (
                    SELECT 0, strftime('%Y-%m-%d %H:00', datetime('now', ?))
                    UNION ALL
                    SELECT hour_index + 1, strftime('%Y-%m-%d %H:00', datetime(hour_label, '+1 hour'))
                    FROM hour_series
                    WHERE hour_index < ?
                )
                SELECT
                    hour_label,
                    COALESCE(SUM(CASE WHEN logs.event_type = 'device_report' THEN 1 ELSE 0 END), 0) AS device_report_count,
                    COALESCE(SUM(CASE WHEN logs.event_type = 'user_action' THEN 1 ELSE 0 END), 0) AS user_action_count
                FROM hour_series
                LEFT JOIN device_event_logs logs ON strftime('%Y-%m-%d %H:00', logs.created_at) = hour_series.hour_label
                GROUP BY hour_label
                ORDER BY hour_label ASC
                """,
                (f"-{hours - 1} hour", hours - 1),
            ).fetchall()
        return [dict(row) for row in rows]
