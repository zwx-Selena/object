
"""设置默认的AIoT服务器配置。
"""

from app.models.aiot_server import AiotServerRepository
from app.models.db import init_db

def main():
    init_db()
    
    # 检查是否已有服务器
    servers, _ = AiotServerRepository.list_servers(1, 10, '')
    
    if not servers:
        # 创建默认服务器
        server_id = AiotServerRepository.create_server(
            server_name='默认AIoT服务器',
            listen_ip='0.0.0.0',
            listen_port=8890,
            is_enabled=True
        )
        print(f"创建默认AIoT服务器已创建，ID: {server_id}")
        print("板子连接地址: 0.0.0.0:8890")
        print("如果ESP32板子需要连接到您的电脑IP:8890")
    else:
        print("已有的AIoT服务器:")
        for server in servers:
            print(f"  - ID: {server['id']}")
            print(f"    名称: {server['server_name']}")
            print(f"    监听: {server['listen_ip']}:{server['listen_port']}")
            print(f"    状态: {'启用' if server['is_enabled'] else '禁用'}")
            print(f"    运行: {'是' if server['is_running'] else '否'}")

if __name__ == '__main__':
    main()

