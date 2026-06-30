<template>
  <view class="page">
    <!-- 顶部头部 -->
    <view class="header">
      <view class="header-content">
        <text class="header-title">设备管理</text>
        <text class="header-subtitle">智能物联网控制中心</text>
      </view>
      <view style="display:flex;align-items:center;gap:12rpx">
        <view class="setting-btn" @click="showUrlConfig = true; configUrl = baseUrl">
          <text class="setting-icon">⚙️</text>
        </view>
        <view class="refresh-btn" @click="refreshDevices">
          <text class="refresh-icon" :class="{ spinning: loading }">🔄</text>
        </view>
      </view>
    </view>

    <!-- 设备概览 -->
    <view class="overview-section">
      <view class="stat-card">
        <text class="stat-value">{{ devices.length }}</text>
        <text class="stat-label">全部设备</text>
      </view>
      <view class="stat-card">
        <text class="stat-value">{{ onlineDeviceCount }}</text>
        <text class="stat-label">在线设备</text>
      </view>
      <view class="stat-card">
        <text class="stat-value">{{ offlineDeviceCount }}</text>
        <text class="stat-label">离线设备</text>
      </view>
    </view>

    <!-- 演示数据提示 -->
    <view v-if="usingDemoData" class="demo-banner">
      <text class="demo-banner-icon">🔌</text>
      <text class="demo-banner-text">无法连接服务器，当前显示演示数据</text>
    </view>

    <!-- 实时上报指示器 -->
    <view v-if="isPolling" class="polling-banner">
      <text class="polling-dot"></text>
      <text class="polling-text">实时上报已开启，每5秒自动刷新状态</text>
    </view>

    <!-- 设备筛选 -->
    <view class="filter-section">
      <view 
        class="filter-item" 
        :class="{ active: activeFilter === 'all' }"
        @click="activeFilter = 'all'"
      >
        <text class="filter-text">全部</text>
      </view>
      <view 
        class="filter-item" 
        :class="{ active: activeFilter === 'online' }"
        @click="activeFilter = 'online'"
      >
        <text class="filter-text">在线</text>
      </view>
      <view 
        class="filter-item" 
        :class="{ active: activeFilter === 'offline' }"
        @click="activeFilter = 'offline'"
      >
        <text class="filter-text">离线</text>
      </view>
    </view>

    <!-- 设备列表 -->
    <scroll-view class="devices-container" scroll-y>
      <!-- 加载状态 -->
      <view v-if="loading" class="loading-section">
        <text class="loading-spinner">⏳</text>
        <text class="loading-text">正在加载设备...</text>
      </view>
      
      <!-- 空状态 -->
      <view v-else-if="filteredDevices.length === 0 && !loading" class="empty-section">
        <text class="empty-icon">📱</text>
        <text class="empty-title">暂无设备</text>
        <text class="empty-desc">请在后台管理系统中添加设备</text>
        <button class="empty-btn" @click="refreshDevices">刷新</button>
      </view>
      
      <!-- 设备卡片列表 -->
      <view v-else class="devices-list">
        <view 
          v-for="device in filteredDevices" 
          :key="device.id" 
          class="device-card"
          :class="{ offline: !device.online_status }"
        >
          <!-- 设备头部 -->
          <view class="device-header">
            <view class="device-info">
              <view class="device-icon" :class="{ offline: !device.online_status }">
                <text class="icon-text">{{ getDeviceIcon(device.category) }}</text>
              </view>
              <view class="device-detail">
                <text class="device-name">{{ device.device_name }}</text>
                <text class="device-id">ID: {{ device.box_id }}</text>
              </view>
            </view>
            <view class="device-status" :class="{ online: device.online_status }">
              <text class="status-dot"></text>
              <text class="status-text">{{ device.online_status ? '在线' : '离线' }}</text>
            </view>
          </view>

          <!-- 设备属性 -->
          <view class="device-attributes">
            <view class="attribute-item">
              <text class="attr-label">服务器</text>
              <text class="attr-value">{{ device.connected_server_name || '未连接' }}</text>
            </view>
            <view class="attribute-item">
              <text class="attr-label">类型</text>
              <text class="attr-value">{{ getDeviceTypeName(device.category) }}</text>
            </view>
            <view class="attribute-item" v-if="device.remark">
              <text class="attr-label">描述</text>
              <text class="attr-value">{{ device.remark }}</text>
            </view>
          </view>

          <!-- 传感器状态 -->
          <view v-if="device.sensor_summary || device.status_summary" class="sensor-section">
            <view v-if="device.sensor_summary" class="sensor-item">
              <text class="sensor-label">🔌 传感器</text>
              <text class="sensor-value">{{ device.sensor_summary }}</text>
            </view>
            <view v-if="device.status_summary" class="sensor-item">
              <text class="sensor-label">📊 运行状态</text>
              <text class="sensor-value status-values">{{ device.status_summary }}</text>
            </view>
          </view>

          <!-- 控制区域 -->
          <view v-if="device.online_status" class="control-section">
            <view class="control-buttons">
              <button 
                class="control-btn primary" 
                @click="openControlPanel(device)"
              >
                <text class="btn-text">控制面板</text>
              </button>
              <button
                class="control-btn secondary"
                @click="sendQuickCommand(device, 'get_status')"
                :disabled="device.commanding"
              >
                <text class="btn-text" v-if="!device.commanding">查询状态</text>
                <text class="btn-text" v-else>发送中...</text>
              </button>
            </view>
          </view>
          
          <!-- 离线提示 -->
          <view v-else class="offline-hint">
            <text class="hint-icon">⚠️</text>
            <text class="hint-text">设备离线，无法操作</text>
          </view>
        </view>
      </view>
    </scroll-view>

    <!-- 服务器地址配置 -->
    <view v-if="showUrlConfig" class="modal-overlay" @click="showUrlConfig = false">
      <view class="modal-content" style="max-width:600rpx" @click.stop>
        <view class="modal-header">
          <text class="modal-title">⚙️ 服务器设置</text>
          <text class="modal-close" @click="showUrlConfig = false">✕</text>
        </view>
        <view class="modal-body">
          <view style="margin-bottom:20rpx">
            <text style="font-size:24rpx;color:#999;display:block;margin-bottom:12rpx">后端服务地址</text>
            <input class="city-input" v-model="configUrl" placeholder="例如: http://192.168.1.100:8888" />
            <text style="font-size:22rpx;color:#999;margin-top:12rpx;display:block">
              手机连接 WiFi 后，输入电脑的局域网 IP 地址
            </text>
          </view>
          <view style="display:flex;gap:16rpx">
            <button class="search-button" style="flex:1" @click="saveServerUrl">保存</button>
            <button class="search-button" style="flex:1;background:#f0f0f0;color:#666" @click="showUrlConfig = false">取消</button>
          </view>
        </view>
      </view>
    </view>

    <!-- 设备控制面板 (模态框) -->
    <view v-if="showControlPanel" class="modal-overlay" @click="closeControlPanel">
      <view class="modal-content control-modal" @click.stop>
        <view class="modal-header">
          <text class="modal-title">🎮 设备控制</text>
          <text class="modal-close" @click="closeControlPanel">✕</text>
        </view>

        <view class="modal-body">
          <view class="selected-device-info">
            <text class="selected-name">{{ selectedDevice?.device_name }}</text>
            <text class="selected-id">ID: {{ selectedDevice?.box_id }}</text>
          </view>

          <!-- 命令组（和首页设备控制一致） -->
          <view class="ctrl-groups">
            <view v-for="group in commandGroups" :key="group.category" class="ctrl-group">
              <text class="ctrl-group-title">{{ group.icon }} {{ group.category }}</text>
              <view class="ctrl-group-list">
                <view
                  v-for="cmd in group.commands"
                  :key="cmd.cmd"
                  class="ctrl-btn"
                  :class="{ sending: sendingCommand }"
                  @click="sendCommand(cmd.cmd)"
                >
                  <text class="ctrl-btn-label">{{ cmd.label }}</text>
                  <text class="ctrl-btn-code">{{ cmd.cmd }}</text>
                </view>
              </view>
            </view>
          </view>

          <!-- 执行结果 -->
          <view v-if="commandResult" class="ctrl-result">
            <text class="ctrl-result-title">执行结果</text>
            <view class="ctrl-result-box">
              <text class="ctrl-result-text">{{ commandResult }}</text>
            </view>
          </view>
        </view>
      </view>
    </view>

    <!-- Toast 提示 -->
    <view v-if="toastMessage" class="toast" :class="{ success: toastType === 'success' }">
      <text class="toast-icon">{{ toastType === 'success' ? '✅' : '⚠️' }}</text>
      <text class="toast-text">{{ toastMessage }}</text>
    </view>
  </view>
</template>

<script>
const STORAGE_KEY = 'agent-mobile-base-url';

export default {
  data() {
    return {
      baseUrl: uni.getStorageSync(STORAGE_KEY) || 'http://localhost:8888',
      devices: [],
      loading: false,
      usingDemoData: false,
      activeFilter: 'all',
      showControlPanel: false,
      selectedDevice: null,
      commandText: '',
      sendingCommand: false,
      commandResult: '',
      quickCommands: [],  // 不再使用旧的快捷命令列表
      commandGroups: [
        {
          category: 'LED 控制', icon: '💡',
          commands: [
            { cmd: 'led_on', label: '开灯' },
            { cmd: 'led_off', label: '关灯' }
          ]
        },
        {
          category: '蜂鸣器控制', icon: '🔔',
          commands: [
            { cmd: 'beep_on', label: '开蜂鸣器' },
            { cmd: 'beep_off', label: '关蜂鸣器' }
          ]
        },
        {
          category: '工作模式', icon: '⚙️',
          commands: [
            { cmd: 'mode_auto', label: '自动模式' },
            { cmd: 'mode_manual', label: '手动模式' }
          ]
        },
        {
          category: '屏幕控制', icon: '🖥️',
          commands: [
            { cmd: 'screen_on', label: '亮屏' },
            { cmd: 'screen_off', label: '熄屏' }
          ]
        },
        {
          category: '数据上报', icon: '📊',
          commands: [
            { cmd: 'report_on', label: '开启上报' },
            { cmd: 'report_off', label: '关闭上报' }
          ]
        },
        {
          category: '状态查询', icon: '📋',
          commands: [
            { cmd: 'get_status', label: '完整状态' },
            { cmd: 'get_sensor', label: '传感器数据' }
          ]
        }
      ],
      toastMessage: '',
      toastType: 'info',
      // 天气
      weatherData: null,
      weatherCity: '成都',
      // 轮询
      isPolling: false,
      _pollTimer: null,
      // 服务器地址配置
      showUrlConfig: false,
      configUrl: ''
    };
  },
  computed: {
    onlineDeviceCount() {
      return this.devices.filter(d => d.online_status).length;
    },
    offlineDeviceCount() {
      return this.devices.filter(d => !d.online_status).length;
    },
    filteredDevices() {
      if (this.activeFilter === 'all') {
        return this.devices;
      } else if (this.activeFilter === 'online') {
        return this.devices.filter(d => d.online_status);
      } else {
        return this.devices.filter(d => !d.online_status);
      }
    },
    normalizedBaseUrl() {
      return (this.baseUrl || '').trim().replace(/\/$/, '');
    },
    // 天气数据
    weatherTemp() {
      return this.weatherData?.data?.current_condition?.[0]?.temp_C || '--°C';
    },
    weatherFeelsLike() {
      const v = this.weatherData?.data?.current_condition?.[0]?.FeelsLikeC;
      return v ? v + '°C' : '--';
    },
    weatherHumidity() {
      const v = this.weatherData?.data?.current_condition?.[0]?.humidity;
      return v ? v + '%' : '--';
    },
    weatherDesc() {
      const cond = this.weatherData?.data?.current_condition?.[0];
      if (!cond) return '点击查询天气';
      const lang = cond.lang_zh?.[0]?.value;
      return lang || cond.weatherDesc?.[0]?.value || '--';
    }
  },
  methods: {
    // 获取天气
    async fetchWeather() {
      try {
        const res = await this.request({
          url: `${this.normalizedBaseUrl}/mobile/weather`,
          method: 'GET',
          data: { city: this.weatherCity }
        });
        this.weatherData = res.data;
      } catch (_) { /* ignore */ }
    },
    // 显示天气详情（弹窗）
    showWeather() {
      uni.showModal({
        title: `🌤️ ${this.weatherCity} 天气`,
        content: `温度：${this.weatherTemp}\n体感：${this.weatherFeelsLike}\n湿度：${this.weatherHumidity}\n描述：${this.weatherDesc}`,
        showCancel: false
      });
    },
    getDemoDevices() {
      return [
        {
          id: 1,
          device_name: '客厅智能灯',
          box_id: 'DEVICE-001',
          category: 'light',
          online_status: true,
          connected_server_name: '服务器 A',
          remark: '客厅主照明设备',
          sensor_summary: '光敏传感器 / GPIO4',
          status_summary: 'LED=on | mode=auto'
        },
        {
          id: 2,
          device_name: '温湿度传感器',
          box_id: 'DEVICE-002',
          category: 'sensor',
          online_status: true,
          connected_server_name: '服务器 A',
          remark: '环境温湿度监测',
          sensor_summary: '温湿度传感器 / GPIO5',
          status_summary: 'temperature=26°C | humidity=60%'
        },
        {
          id: 3,
          device_name: '智能门锁',
          box_id: 'DEVICE-003',
          category: 'lock',
          online_status: false,
          connected_server_name: '服务器 B',
          remark: '入户门禁控制',
          sensor_summary: '',
          status_summary: ''
        }
      ];
    },
    getDeviceIcon(category) {
      const icons = {
        light: '💡',
        sensor: '🌡️',
        lock: '🔒',
        switch: '🔌',
        camera: '📷',
        speaker: '🔊'
      };
      return icons[category] || '📱';
    },
    getDeviceTypeName(category) {
      const names = {
        light: '智能灯',
        sensor: '传感器',
        lock: '智能锁',
        switch: '开关',
        camera: '摄像头',
        speaker: '音箱'
      };
      return names[category] || '其他设备';
    },
    async refreshDevices() {
      if (this.loading) return;
      this.loading = true;
      this.toastMessage = '';
      
      try {
        const response = await this.request({
          url: `${this.normalizedBaseUrl}/mobile/devices`,
          method: 'GET',
          timeout: 30000
        });
        
        if (response.statusCode === 200) {
          const body = response.data || {};
          if (body.success && body.devices) {
            this.devices = body.devices.map(d => ({
              ...d,
              online_status: d.online_status || d.online || d.status === 'online',
              commanding: false
            }));
            this.showToast('刷新成功', 'success');
            this.usingDemoData = false;
          } else {
            this.showToast(body.message || '获取设备列表失败', 'error');
          }
        } else {
          this.showToast('网络请求失败', 'error');
        }
      } catch (error) {
        console.error('获取设备列表失败:', error);
        this.showToast('网络连接异常，请检查后端服务', 'error');
        this.devices = this.getDemoDevices();
        this.usingDemoData = true;
      } finally {
        this.loading = false;
      }
    },
    openControlPanel(device) {
      this.selectedDevice = device;
      this.commandResult = '';
      this.showControlPanel = true;
    },
    closeControlPanel() {
      this.showControlPanel = false;
      this.selectedDevice = null;
      this.commandText = '';
      this.commandResult = '';
    },
    async sendQuickCommand(device, command) {
      device.commanding = true;
      
      try {
        const response = await this.request({
          url: `${this.normalizedBaseUrl}/mobile/device/command`,
          method: 'POST',
          header: {
            'Content-Type': 'application/json'
          },
          data: {
            device_id: device.box_id,
            command: command
          },
          timeout: 30000
        });
        
        const body = response.data || {};
        if (body.success) {
          const msg = body.result || '命令已发送';
          this.showToast(msg, 'success');
          this._handleCommandResult(command);
        } else {
          this.showToast((body.error || body.message || '发送失败'), 'error');
        }
      } catch (error) {
        this.showToast('发送命令失败：' + (error.errMsg || error.message || '网络错误'), 'error');
      } finally {
        device.commanding = false;
      }
    },

    // 命令发送成功后的处理（刷新状态 / 启动轮询）
    _handleCommandResult(command) {
      // 查询类命令 → 立即刷新设备状态
      if (['get_status', 'get_sensor'].includes(command)) {
        setTimeout(() => this.refreshDevices(), 500);
      }
      // 开启上报 → 启动轮询
      if (command === 'report_on') {
        this.startStatusPolling();
      }
      // 关闭上报 → 停止轮询
      if (command === 'report_off') {
        this.stopStatusPolling();
      }
    },

    // 启动实时状态轮询（每5秒刷新）
    startStatusPolling() {
      this.stopStatusPolling();
      this.isPolling = true;
      uni.showToast({ title: '已开启实时上报', icon: 'success' });
      this._pollTimer = setInterval(() => {
        this.refreshDevices();
      }, 5000);
    },

    // 停止状态轮询
    stopStatusPolling() {
      if (this._pollTimer) {
        clearInterval(this._pollTimer);
        this._pollTimer = null;
      }
      this.isPolling = false;
    },

    // 保存服务器地址
    saveServerUrl() {
      const url = (this.configUrl || '').trim().replace(/\/$/, '');
      if (!url) {
        uni.showToast({ title: '请输入服务器地址', icon: 'none' });
        return;
      }
      uni.setStorageSync(STORAGE_KEY, url);
      this.baseUrl = url;
      this.showUrlConfig = false;
      uni.showToast({ title: '已保存，正在刷新...', icon: 'success' });
      this.refreshDevices();
      this.fetchWeather();
    },
    async sendCommand(command) {
      if (!this.selectedDevice || this.sendingCommand) return;

      this.sendingCommand = true;
      this.commandResult = '';

      try {
        const response = await this.request({
          url: `${this.normalizedBaseUrl}/mobile/device/command`,
          method: 'POST',
          header: {
            'Content-Type': 'application/json'
          },
          data: {
            device_id: this.selectedDevice.box_id,
            command: command
          },
          timeout: 15000
        });

        const body = response.data || {};
        if (body.success) {
          const msg = body.result || '命令已发送';
          this.commandResult = '✅ ' + msg;
          this.showToast(msg, 'success');
          this._handleCommandResult(command);
        } else {
          this.commandResult = '❌ ' + (body.error || body.message || '命令执行失败');
          this.showToast('发送失败', 'error');
        }
      } catch (error) {
        this.commandResult = '网络错误: ' + (error.errMsg || error.message || '连接失败');
        this.showToast('发送失败', 'error');
      } finally {
        this.sendingCommand = false;
      }
    },
    showToast(message, type = 'info') {
      this.toastMessage = message;
      this.toastType = type;
      setTimeout(() => {
        this.toastMessage = '';
      }, 3000);
    },
    request(options) {
      return new Promise((resolve, reject) => {
        uni.request({
          ...options,
          success: resolve,
          fail: reject
        });
      });
    }
  },
  onLoad() {
    this.refreshDevices();
    this.fetchWeather();
  },
  onShow() {
    this.refreshDevices();
  },
  onHide() {
    this.stopStatusPolling();
  }
};
</script>

<style lang="scss">
.page {
  min-height: 100vh;
  background: linear-gradient(180deg, #f5f7fa 0%, #e4e8ec 100%);
  display: flex;
  flex-direction: column;
  padding-bottom: env(safe-area-inset-bottom);
}

/* 头部 */
.header {
  background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
  padding: 40rpx 30rpx 30rpx;
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  box-shadow: 0 8rpx 32rpx rgba(0, 0, 0, 0.15);
}

.header-content {
  flex: 1;
}

.header-title {
  color: #ffffff;
  font-size: 44rpx;
  font-weight: 700;
  display: block;
  margin-bottom: 8rpx;
}

.header-subtitle {
  color: rgba(255, 255, 255, 0.7);
  font-size: 26rpx;
  display: block;
}

.setting-btn {
  width: 56rpx; height: 56rpx;
  border-radius: 50%;
  background: rgba(255,255,255,0.1);
  display: flex; align-items: center; justify-content: center;
}
.setting-btn:active { background: rgba(255,255,255,0.2); transform: scale(0.9); }
.setting-icon { font-size: 28rpx; }

.refresh-btn {
  width: 80rpx;
  height: 80rpx;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.1);
  display: flex;
  align-items: center;
  justify-content: center;
}

.refresh-icon {
  font-size: 40rpx;
  transition: transform 0.3s ease;
}

.refresh-icon.spinning {
  animation: spin 1s linear infinite;
}

@keyframes spin {
  from {
    transform: rotate(0deg);
  }
  to {
    transform: rotate(360deg);
  }
}

/* 概览区域 */
.overview-section {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 16rpx;
  padding: 24rpx 30rpx;
}

.stat-card {
  background: #ffffff;
  border-radius: 24rpx;
  padding: 24rpx 16rpx;
  display: flex;
  flex-direction: column;
  align-items: center;
  box-shadow: 0 4rpx 20rpx rgba(0, 0, 0, 0.05);
  transition: all 0.2s ease;
}

.stat-card:active { transform: scale(0.95); }

.stat-card:first-child .stat-value { color: #667eea; }
.stat-card:nth-child(2) .stat-value { color: #44bb66; }
.stat-card:nth-child(3) .stat-value { color: #ff6b6b; }

.stat-value {
  font-size: 48rpx;
  font-weight: 700;
  margin-bottom: 8rpx;
}

.stat-label {
  color: #888;
  font-size: 24rpx;
  font-weight: 500;
}

/* 筛选区域 */
.filter-section {
  display: flex;
  gap: 12rpx;
  padding: 0 30rpx 20rpx;
}

.filter-item {
  flex: 1;
  padding: 18rpx 0;
  border-radius: 28rpx;
  background: rgba(255, 255, 255, 0.8);
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.25s ease;
}

.filter-item:active { transform: scale(0.95); }

.filter-item.active {
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  box-shadow: 0 6rpx 20rpx rgba(102, 126, 234, 0.25);
}

.filter-text {
  font-size: 26rpx;
  color: #999;
  font-weight: 500;
}

.filter-item.active .filter-text {
  color: #ffffff;
  font-weight: 600;
}

/* 设备列表容器 */
.devices-container {
  flex: 1;
  padding: 0 30rpx;
  min-height: 0;
}

/* 加载状态 */
.loading-section {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 100rpx 0;
}

.loading-spinner {
  font-size: 80rpx;
  margin-bottom: 20rpx;
  animation: spin 1s linear infinite;
}

.loading-text {
  color: #666666;
  font-size: 28rpx;
}

/* 空状态 */
.empty-section {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 100rpx 20rpx;
}

.empty-icon {
  font-size: 120rpx;
  margin-bottom: 24rpx;
}

.empty-title {
  color: #1a1a2e;
  font-size: 36rpx;
  font-weight: 600;
  margin-bottom: 12rpx;
}

.empty-desc {
  color: #666666;
  font-size: 26rpx;
  text-align: center;
  margin-bottom: 30rpx;
}

.empty-btn {
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: #ffffff;
  border: none;
  border-radius: 32rpx;
  padding: 20rpx 48rpx;
  font-size: 28rpx;
}

/* 设备列表 */
.devices-list {
  padding-bottom: 40rpx;
}

/* 设备卡片 */
.device-card {
  background: #ffffff;
  border-radius: 28rpx;
  padding: 28rpx;
  margin-bottom: 20rpx;
  box-shadow: 0 6rpx 28rpx rgba(0, 0, 0, 0.06);
  transition: all 0.25s ease;
  border: 2rpx solid rgba(255, 255, 255, 0.8);
}

.device-card:active {
  transform: scale(0.97);
  box-shadow: 0 2rpx 12rpx rgba(0, 0, 0, 0.08);
}

.device-card.offline {
  opacity: 0.7;
}

/* 设备头部 */
.device-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20rpx;
}

.device-info {
  display: flex;
  align-items: center;
  gap: 16rpx;
}

.device-icon {
  width: 88rpx;
  height: 88rpx;
  border-radius: 24rpx;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 6rpx 18rpx rgba(102, 126, 234, 0.3);
}

.device-icon.offline {
  background: linear-gradient(135deg, #b0b0b0 0%, #888888 100%);
  box-shadow: 0 4rpx 12rpx rgba(0, 0, 0, 0.1);
}

.icon-text {
  font-size: 48rpx;
}

.device-detail {
  display: flex;
  flex-direction: column;
  gap: 6rpx;
}

.device-name {
  color: #1a1a2e;
  font-size: 32rpx;
  font-weight: 600;
}

.device-id {
  color: #999999;
  font-size: 24rpx;
}

.device-status {
  display: flex;
  align-items: center;
  gap: 8rpx;
  padding: 10rpx 16rpx;
  border-radius: 20rpx;
  background: rgba(255, 68, 68, 0.1);
}

.device-status.online {
  background: rgba(68, 255, 136, 0.1);
}

.status-dot {
  width: 16rpx;
  height: 16rpx;
  border-radius: 50%;
  background: #ff4444;
}

.device-status.online .status-dot {
  background: #44ff88;
  box-shadow: 0 0 8rpx #44ff88;
}

.status-text {
  font-size: 22rpx;
  color: #ff4444;
  font-weight: 500;
}

.device-status.online .status-text {
  color: #44ff88;
}

/* 设备属性 */
.device-attributes {
  border-top: 2rpx solid #f0f0f0;
  padding-top: 16rpx;
  margin-bottom: 20rpx;
}

.attribute-item {
  display: flex;
  justify-content: space-between;
  padding: 10rpx 0;
}

.attr-label {
  color: #999999;
  font-size: 24rpx;
}

.attr-value {
  color: #1a1a2e;
  font-size: 26rpx;
  font-weight: 500;
}

/* 传感器状态 */
.sensor-section {
  border-top: 2rpx solid #f0f0f0;
  padding-top: 16rpx;
  margin-bottom: 16rpx;
}

.sensor-item {
  display: flex;
  align-items: flex-start;
  gap: 12rpx;
  padding: 8rpx 0;
}

.sensor-label {
  color: #999999;
  font-size: 24rpx;
  white-space: nowrap;
  min-width: 5em;
}

.sensor-value {
  color: #1a1a2e;
  font-size: 24rpx;
  line-height: 1.5;
  flex: 1;
  word-break: break-all;
}

.sensor-value.status-values {
  color: #667eea;
  font-family: monospace;
  font-size: 22rpx;
}

/* 控制区域 */
.control-section {
  padding-top: 16rpx;
  border-top: 2rpx solid #f0f0f0;
}

.control-buttons {
  display: flex;
  gap: 16rpx;
}

.control-btn {
  flex: 1;
  height: 76rpx;
  border-radius: 22rpx;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 26rpx;
  border: none;
  transition: all 0.25s ease;
}

.control-btn:active {
  transform: scale(0.94);
}

.control-btn.primary {
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: #ffffff;
  box-shadow: 0 6rpx 16rpx rgba(102, 126, 234, 0.25);
}

.control-btn.secondary {
  background: #f0f2f6;
  color: #667eea;
  font-weight: 500;
}

.control-btn[disabled] {
  opacity: 0.5;
}

.btn-text {
  font-weight: 500;
}

/* 离线提示 */
.offline-hint {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10rpx;
  padding: 20rpx;
  background: rgba(255, 68, 68, 0.05);
  border-radius: 18rpx;
  margin-top: 16rpx;
  border: 2rpx solid rgba(255, 68, 68, 0.08);
}

.hint-icon {
  font-size: 28rpx;
}

.hint-text {
  color: #ff4444;
  font-size: 26rpx;
}

/* 模态框 */
.modal-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 999;
  padding: 30rpx;
}

.modal-content {
  width: 100%;
  max-width: 700rpx;
  background: #ffffff;
  border-radius: 32rpx;
  overflow: hidden;
  box-shadow: 0 8rpx 32rpx rgba(0, 0, 0, 0.2);
}

.modal-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 30rpx;
  border-bottom: 2rpx solid #f0f0f0;
}

.modal-title {
  font-size: 34rpx;
  font-weight: 600;
  color: #1a1a2e;
}

.modal-close {
  width: 60rpx;
  height: 60rpx;
  border-radius: 50%;
  background: #f5f7fa;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 32rpx;
  color: #999999;
}

.modal-body {
  padding: 30rpx;
}

.selected-device-info {
  background: linear-gradient(135deg, rgba(102, 126, 234, 0.1) 0%, rgba(118, 75, 162, 0.1) 100%);
  border-radius: 20rpx;
  padding: 24rpx;
  margin-bottom: 24rpx;
}

.selected-name {
  display: block;
  font-size: 30rpx;
  font-weight: 600;
  color: #1a1a2e;
  margin-bottom: 8rpx;
}

.selected-id {
  display: block;
  font-size: 24rpx;
  color: #666666;
}

/* 命令组（和首页设备控制一致） */
.ctrl-groups {
  display: flex;
  flex-direction: column;
  gap: 20rpx;
  margin-top: 20rpx;
}

.ctrl-group {
  background: #f8f9fb;
  border-radius: 20rpx;
  padding: 20rpx;
}

.ctrl-group-title {
  display: block;
  font-size: 26rpx;
  font-weight: 600;
  color: #1a1a2e;
  margin-bottom: 16rpx;
}

.ctrl-group-list {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 12rpx;
}

.ctrl-btn {
  background: #ffffff;
  border-radius: 16rpx;
  padding: 20rpx 16rpx;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6rpx;
  box-shadow: 0 2rpx 8rpx rgba(0, 0, 0, 0.06);
  transition: all 0.2s ease;
}

.ctrl-btn:active {
  transform: scale(0.95);
  box-shadow: 0 2rpx 4rpx rgba(0, 0, 0, 0.1);
}

.ctrl-btn.sending {
  opacity: 0.6;
}

.ctrl-btn-label {
  font-size: 26rpx;
  font-weight: 500;
  color: #1a1a2e;
}

.ctrl-btn-code {
  font-size: 20rpx;
  color: #667eea;
  font-family: monospace;
}

/* 执行结果 */
.ctrl-result {
  margin-top: 24rpx;
}

.ctrl-result-title {
  display: block;
  font-size: 24rpx;
  font-weight: 600;
  color: #1a1a2e;
  margin-bottom: 12rpx;
}

.ctrl-result-box {
  background: #1a1a2e;
  border-radius: 16rpx;
  padding: 20rpx;
  min-height: 60rpx;
}

.ctrl-result-text {
  color: #44ff88;
  font-size: 26rpx;
  line-height: 1.6;
  font-family: monospace;
}

.modal-footer {
  display: flex;
  gap: 16rpx;
  padding: 24rpx 30rpx;
  border-top: 2rpx solid #f0f0f0;
}

.modal-btn {
  flex: 1;
  height: 88rpx;
  border-radius: 24rpx;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 30rpx;
  border: none;
  font-weight: 500;
}

.modal-btn.cancel {
  background: #f5f7fa;
  color: #666666;
}

.modal-btn.confirm {
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: #ffffff;
  box-shadow: 0 4rpx 12rpx rgba(102, 126, 234, 0.3);
}

.modal-btn[disabled] {
  opacity: 0.5;
}

/* Toast */
.toast {
  position: fixed;
  bottom: 120rpx;
  left: 50%;
  transform: translateX(-50%);
  background: rgba(26, 26, 46, 0.95);
  border-radius: 40rpx;
  padding: 20rpx 36rpx;
  display: flex;
  align-items: center;
  gap: 12rpx;
  box-shadow: 0 8rpx 32rpx rgba(0, 0, 0, 0.2);
  z-index: 1000;
}

.toast.success {
  background: rgba(68, 255, 136, 0.95);
}

.toast-icon {
  font-size: 32rpx;
}

.toast-text {
  color: #ffffff;
  font-size: 26rpx;
}

.toast.success .toast-text {
  color: #1a1a2e;
}

/* 实时上报指示器 */
.polling-banner {
  display: flex;
  align-items: center;
  gap: 12rpx;
  padding: 14rpx 30rpx;
  background: #d4edda;
  border-bottom: 2rpx solid #c3e6cb;
}

.polling-dot {
  width: 14rpx;
  height: 14rpx;
  border-radius: 50%;
  background: #28a745;
  animation: polling-pulse 1.5s infinite;
}

@keyframes polling-pulse {
  0% { opacity: 1; transform: scale(1); }
  50% { opacity: 0.4; transform: scale(0.8); }
  100% { opacity: 1; transform: scale(1); }
}

.polling-text {
  color: #155724;
  font-size: 24rpx;
  flex: 1;
}

/* 演示数据提示 */
.demo-banner {
  display: flex;
  align-items: center;
  gap: 10rpx;
  padding: 16rpx 30rpx;
  background: #fff3cd;
  border-bottom: 2rpx solid #ffc107;
}

.demo-banner-icon {
  font-size: 28rpx;
}

.demo-banner-text {
  color: #856404;
  font-size: 24rpx;
  flex: 1;
}
</style>
