<template>
  <view class="page">
    <!-- 顶部头部 -->
    <view class="header">
      <view class="header-content">
        <text class="header-title">AI 盒子</text>
        <text class="header-subtitle">智能物联网助手</text>
      </view>
      <view style="display:flex;align-items:center;gap:12rpx">
        <!-- [TTS模块] 自动朗读开关 -->
        <view class="setting-btn" :class="{ 'auto-tts-on': autoTTS }" @click="toggleAutoTTS">
          <text class="setting-icon">{{ autoTTS ? '🔊' : '🔇' }}</text>
        </view>
        <view class="status-badge" :class="{ connected: true }">
          <text class="status-dot"></text>
          <text class="status-text">在线</text>
        </view>
        <view class="setting-btn" @click="showUrlConfig = true; configUrl = baseUrl">
          <text class="setting-icon">⚙️</text>
        </view>
      </view>
    </view>

    <!-- 天气卡片 -->
    <view class="weather-card" @click="showWeatherModal">
      <view class="weather-card-left">
        <text class="weather-card-city">{{ weatherCity }}</text>
        <text class="weather-card-temp">{{ weatherTemp }}</text>
      </view>
      <view class="weather-card-right">
        <text class="weather-card-desc">{{ weatherDesc }}</text>
        <view class="weather-card-meta">
          <text>体感 {{ weatherFeelsLike }}</text>
          <text>湿度 {{ weatherHumidity }}</text>
        </view>
      </view>
    </view>

    <!-- 设备运行状态 -->
    <view v-if="homeDevice" class="device-status-bar">
      <view class="dsb-header">
        <text class="dsb-title">📊 设备运行状态</text>
        <text v-if="homePolling" class="dsb-live">● 实时</text>
        <view class="dsb-badges">
          <text class="dsb-badge">全部 {{ homeDevices.length }}</text>
          <text class="dsb-badge online">{{ homeOnlineCount }} 在线</text>
          <text class="dsb-badge offline">{{ homeOfflineCount }} 离线</text>
        </view>
      </view>
      <view class="dsb-device">
        <view class="dsb-device-head">
          <text class="dsb-device-icon">{{ getHomeDeviceIcon(homeDevice.category) }}</text>
          <text class="dsb-device-name">{{ homeDevice.device_name }}</text>
          <text class="dsb-device-status" :class="{ on: homeDevice.online_status }">
            {{ homeDevice.online_status ? '在线' : '离线' }}
          </text>
        </view>
        <view v-if="homeStatusFields.length > 0" class="dsb-fields">
          <view v-for="field in homeStatusFields" :key="field.key" class="dsb-field">
            <text class="dsb-field-icon">{{ statusIconMap[field.key] || '📡' }}</text>
            <text class="dsb-field-label">{{ field.key }}</text>
            <text class="dsb-field-value" :class="{ active: field.value === 'on' || field.value === 'online' }">
              {{ field.value }}
            </text>
          </view>
        </view>
        <view v-else class="dsb-empty">
          <text>暂无运行数据，点击下方设备控制查询状态</text>
        </view>
      </view>
      <view v-if="homeDevices.length > 1" class="dsb-more" @click="switchTab('/pages/device/device')">
        <text>查看全部 {{ homeDevices.length }} 台设备 ›</text>
      </view>
    </view>

    <!-- 快捷功能卡片 -->
    <view class="quick-actions">
      <view class="quick-card" @click="showWeatherModal">
        <text class="quick-icon">🌤️</text>
        <text class="quick-title">天气查询</text>
      </view>
      <view class="quick-card" @click="switchTab('/pages/device/device')">
        <text class="quick-icon">📱</text>
        <text class="quick-title">设备管理</text>
      </view>
      <view class="quick-card" @click="showDeviceControl">
        <text class="quick-icon">⚙️</text>
        <text class="quick-title">设备控制</text>
      </view>
    </view>

    <!-- 消息列表区域 -->
    <scroll-view 
      class="messages-container" 
      scroll-y 
      :scroll-top="scrollTop" 
      scroll-with-animation
      @scrolltoupper="loadMore"
    >
      <view class="messages-list">
        <!-- 欢迎区域 -->
        <view v-if="messages.length === 0" class="welcome-section">
          <view class="welcome-icon">🤖</view>
          <text class="welcome-title">你好！我是 AI 盒子助手</text>
          <text class="welcome-desc">我可以帮您管理 IoT 设备、查询天气、以及进行智能对话。</text>
        </view>

        <!-- 消息列表 -->
        <view 
          v-for="(item, index) in messages" 
          :key="item.id" 
          class="message-item"
          :class="{ user: item.role === 'user', ai: item.role === 'assistant' }"
        >
          <view class="message-avatar">
            <text v-if="item.role === 'user'" class="avatar-text">我</text>
            <text v-else class="avatar-text">AI</text>
          </view>
          <view class="message-content">
            <view class="message-bubble" :class="{ thinking: item.thinking }">
              <text v-if="item.thinking" class="thinking-text">正在思考...</text>
              <text v-else class="message-text">{{ item.displayText }}</text>
            </view>
            <view class="message-meta">
              <text v-if="item.model" class="model-name">{{ item.model }}</text>
              <text class="message-time">{{ item.time }}</text>
              <!-- [TTS模块] 语音播放按钮：支持播放中/暂停状态切换 -->
              <view 
                v-if="item.role === 'assistant' && !item.thinking && item.text" 
                class="tts-btn" 
                @click="onTTSBtnClick(item)"
              >
                <text class="tts-icon" v-if="item.playing">⏸️</text>
                <text class="tts-icon" v-else>🔈</text>
              </view>
            </view>
          </view>
        </view>
      </view>
    </scroll-view>

    <!-- 指令菜单（快捷指令标签） -->
    <view v-if="messages.length === 0" class="quick-prompts">
      <view class="prompt-chip" @click="applyQuickPrompt('查看我的设备')">
        <text class="prompt-icon">📱</text>
        <text class="prompt-text">查看我的设备</text>
      </view>
      <view class="prompt-chip" @click="applyQuickPrompt('今天天气怎么样')">
        <text class="prompt-icon">🌤️</text>
        <text class="prompt-text">今天天气</text>
      </view>
      <view class="prompt-chip" @click="applyQuickPrompt('打开所有灯')">
        <text class="prompt-icon">💡</text>
        <text class="prompt-text">打开所有灯</text>
      </view>
      <view class="prompt-chip" @click="applyQuickPrompt('你能做什么')">
        <text class="prompt-icon">🤖</text>
        <text class="prompt-text">我能做什么</text>
      </view>
    </view>

    <!-- 输入区域 -->
    <view class="input-section">
      <view class="input-wrapper">
        <textarea
          class="input-box"
          v-model="draft"
          maxlength="1000"
          placeholder="请输入您想对我说的话..."
          auto-height
          :maxheight="120"
          @confirm="sendMessage"
        />
        <view class="input-actions">
          <button class="action-btn" :class="{ active: recording }" @click="toggleVoiceInput">
            <text class="btn-icon">🎤</text>
          </button>
          <button 
            class="action-btn primary" 
            :disabled="!draft.trim() || isSending"
            @click="sendMessage"
            :loading="isSending"
          >
            <text v-if="!isSending" class="btn-icon">✉️</text>
            <text v-else class="btn-icon">⏳</text>
          </button>
        </view>
      </view>
      
      <!-- 错误提示 -->
      <view v-if="errorMessage" class="error-toast" @click="errorMessage = ''">
        <text class="error-icon">⚠️</text>
        <text class="error-text">{{ errorMessage }}</text>
      </view>
    </view>

    <!-- 天气查询弹窗 -->
    <view v-if="showWeather" class="modal-overlay" @click="showWeather = false">
      <view class="modal-content weather-modal" @click.stop>
        <view class="modal-header">
          <text class="modal-title">天气查询</text>
          <text class="modal-close" @click="showWeather = false">✕</text>
        </view>
        
        <view class="modal-body">
          <view class="search-section">
            <input class="city-input" v-model="weatherCity" placeholder="请输入城市名称" />
            <button class="search-button" @click="fetchWeather" :disabled="weatherLoading">
              {{ weatherLoading ? '查询中...' : '查询' }}
            </button>
          </view>
          
          <view v-if="weatherError" class="error-display">{{ weatherError }}</view>
          
          <view v-if="weatherData" class="weather-display">
            <view class="weather-main">
              <text class="city-name">{{ weatherData.city }}</text>
              <text class="temperature">{{ weatherTemp }}°C</text>
              <text class="weather-desc">{{ weatherDesc }}</text>
            </view>
            
            <view class="weather-details">
              <view class="detail-item">
                <text class="detail-label">体感温度</text>
                <text class="detail-value">{{ weatherFeelsLike }}°C</text>
              </view>
              <view class="detail-item">
                <text class="detail-label">湿度</text>
                <text class="detail-value">{{ weatherHumidity }}%</text>
              </view>
            </view>
          </view>
        </view>
      </view>
    </view>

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
              手机连接 WiFi 后，输入电脑的局域网 IP 地址。
              长按顶部标题可重新打开此设置。
            </text>
          </view>
          <view style="display:flex;gap:16rpx">
            <button class="search-button" style="flex:1" @click="saveServerUrl">保存</button>
            <button class="search-button" style="flex:1;background:#f0f0f0;color:#666" @click="showUrlConfig = false">取消</button>
          </view>
        </view>
      </view>
    </view>

    <!-- 设备控制弹窗 -->
    <view v-if="showDevControl" class="modal-overlay" @click="closeDeviceControl">
      <view class="modal-content control-modal" @click.stop>
        <view class="modal-header">
          <text class="modal-title">🎮 设备控制</text>
          <text class="modal-close" @click="closeDeviceControl">✕</text>
        </view>

        <view class="modal-body">
          <!-- 设备信息 -->
          <view v-if="devControlDevice" class="dev-info">
            <text class="dev-info-name">{{ devControlDevice.device_name }}</text>
            <text class="dev-info-id">ID: {{ devControlDevice.box_id }}</text>
            <text class="dev-info-status" :class="{ online: devControlDevice.online_status }">
              {{ devControlDevice.online_status ? '在线' : '离线' }}
            </text>
          </view>
          <view v-else class="empty-device-hint">
            <text>暂无可控设备，请先在后台添加设备</text>
          </view>

          <!-- 命令按钮组 -->
          <view v-if="devControlDevice && devControlDevice.online_status" class="cmd-groups">
            <view
              v-for="group in commandGroups"
              :key="group.category"
              class="cmd-group"
            >
              <text class="cmd-group-title">{{ group.icon }} {{ group.category }}</text>
              <view class="cmd-group-list">
                <view
                  v-for="cmd in group.commands"
                  :key="cmd.cmd"
                  class="cmd-btn"
                  :class="{ sending: sendingDevCommand }"
                  @click="sendDeviceCommand(cmd.cmd)"
                >
                  <text class="cmd-btn-label">{{ cmd.label }}</text>
                  <text class="cmd-btn-code">{{ cmd.cmd }}</text>
                </view>
              </view>
            </view>
          </view>

          <!-- 离线提示 -->
          <view v-if="devControlDevice && !devControlDevice.online_status" class="offline-hint">
            <text>⚠️ 设备离线，无法发送命令</text>
          </view>

          <!-- 执行结果 -->
          <view v-if="devControlResult" class="cmd-result">
            <text class="cmd-result-title">执行结果</text>
            <view class="cmd-result-box">
              <text class="cmd-result-text">{{ devControlResult }}</text>
            </view>
          </view>
        </view>
      </view>
    </view>
  </view>
</template>

<script>
const STORAGE_KEY = 'agent-mobile-base-url';
const AUTO_TTS_KEY = 'agent-auto-tts-enabled';

// 设备状态图标映射
const STATUS_ICON_MAP = {
  LED: '💡', mode: '⚙️', temperature: '🌡️', humidity: '💧',
  beep: '🔔', light: '☀️', human: '🚶', screen: '🖥️',
  wifi: '📶', tcp: '🔌', device_ip: '📟'
};

// 设备命令组（6类12个命令）- 模块级常量，避免在 data() 中造成 SSR 初始化负担
const COMMAND_GROUPS = [
  {
    category: 'LED 控制',
    icon: '💡',
    commands: [
      { cmd: 'led_on', label: '开灯' },
      { cmd: 'led_off', label: '关灯' }
    ]
  },
  {
    category: '蜂鸣器控制',
    icon: '🔔',
    commands: [
      { cmd: 'beep_on', label: '开蜂鸣器' },
      { cmd: 'beep_off', label: '关蜂鸣器' }
    ]
  },
  {
    category: '工作模式',
    icon: '⚙️',
    commands: [
      { cmd: 'mode_auto', label: '自动模式' },
      { cmd: 'mode_manual', label: '手动模式' }
    ]
  },
  {
    category: '屏幕控制',
    icon: '🖥️',
    commands: [
      { cmd: 'screen_on', label: '亮屏' },
      { cmd: 'screen_off', label: '熄屏' }
    ]
  },
  {
    category: '数据上报',
    icon: '📊',
    commands: [
      { cmd: 'report_on', label: '开启上报' },
      { cmd: 'report_off', label: '关闭上报' }
    ]
  },
  {
    category: '状态查询',
    icon: '📋',
    commands: [
      { cmd: 'get_status', label: '完整状态' },
      { cmd: 'get_sensor', label: '传感器数据' }
    ]
  }
];

export default {
  data() {
    return {
      baseUrl: uni.getStorageSync(STORAGE_KEY) || 'http://localhost:8888',
      draft: '',
      isSending: false,
      recording: false,
      errorMessage: '',
      messages: [],
      scrollTop: 0,
      nextMessageId: 1,
      showWeather: false,
      weatherCity: '成都',
      weatherLoading: false,
      weatherError: '',
      weatherData: null,
      // 设备控制
      showDevControl: false,
      devControlDevice: null,
      devControlResult: '',
      sendingDevCommand: false,
      devicesForControl: [],
      commandGroups: COMMAND_GROUPS,
      // 首页设备状态
      homeDevices: [],
      homePolling: false,
      _homePollTimer: null,
      _audioRecorder: null,
      // 服务器地址配置
      showUrlConfig: false,
      configUrl: '',
      // [TTS模块] 自动朗读开关
      autoTTS: false,
      // [TTS模块] 内部音频播放器实例
      _innerAudio: null,
      // [TTS模块] 当前正在播放TTS的消息ID
      _playingMsgId: null,
    };
  },
  computed: {
    normalizedBaseUrl() {
      return (this.baseUrl || '').trim().replace(/\/$/, '');
    },
    weatherTemp() {
      return this.weatherData?.data?.current_condition?.[0]?.temp_C || '--';
    },
    weatherFeelsLike() {
      return this.weatherData?.data?.current_condition?.[0]?.FeelsLikeC || '--';
    },
    weatherHumidity() {
      return this.weatherData?.data?.current_condition?.[0]?.humidity || '--';
    },
    weatherDesc() {
      const cond = this.weatherData?.data?.current_condition?.[0];
      if (!cond) return '';
      const lang = cond.lang_zh?.[0]?.value;
      return lang || cond.weatherDesc?.[0]?.value || '暂无描述';
    },
    // 首页设备状态
    homeOnlineCount() {
      return this.homeDevices.filter(d => d.online_status).length;
    },
    homeOfflineCount() {
      return this.homeDevices.filter(d => !d.online_status).length;
    },
    homeDevice() {
      return this.homeDevices.find(d => d.online_status) || this.homeDevices[0] || null;
    },
    homeStatusFields() {
      if (!this.homeDevice || !this.homeDevice.status_summary) return [];
      return this.homeDevice.status_summary.split('|').map(s => {
        const parts = s.trim().split('=');
        return { key: parts[0]?.trim() || '', value: parts[1]?.trim() || '' };
      }).filter(f => f.key);
    },
    statusIconMap() { return STATUS_ICON_MAP; }
  },
  methods: {
    // 应用快捷提示并发送
    applyQuickPrompt(text) {
      this.draft = text;
      this.sendMessage();
    },
    
    // 切换标签页
    switchTab(url) {
      uni.navigateTo({ url });
    },

    // 获取设备列表（用于控制弹窗）
    async fetchDevicesForControl() {
      try {
        const response = await this.request({
          url: `${this.normalizedBaseUrl}/mobile/devices`,
          method: 'GET',
          timeout: 10000
        });
        const body = response.data || {};
        if (body.success && body.devices && body.devices.length > 0) {
          this.devicesForControl = body.devices;
          return;
        }
      } catch (error) {
        console.error('获取设备列表失败:', error);
      }
      // 网络不可用或没有设备时，使用演示数据
      this.devicesForControl = [
        { id: 1, device_name: '客厅智能灯', box_id: 'DEVICE-001', online_status: 1 },
        { id: 2, device_name: '温湿度传感器', box_id: 'DEVICE-002', online_status: 1 },
        { id: 3, device_name: '智能门锁', box_id: 'DEVICE-003', online_status: 0 },
      ];
    },

    // 显示设备控制弹窗
    async showDeviceControl() {
      this.devControlResult = '';
      this.devControlDevice = null;
      this.showDevControl = true;

      // 获取设备列表
      await this.fetchDevicesForControl();

      // 优先选择第一个在线设备
      const onlineDevice = this.devicesForControl.find(d => d.online_status);
      if (onlineDevice) {
        this.devControlDevice = onlineDevice;
      } else if (this.devicesForControl.length > 0) {
        this.devControlDevice = this.devicesForControl[0];
      } else {
        this.devControlDevice = null;
      }
    },

    // 关闭设备控制弹窗
    closeDeviceControl() {
      this.showDevControl = false;
      this.devControlDevice = null;
      this.devControlResult = '';
      this.sendingDevCommand = false;
    },

    // 发送设备命令
    async sendDeviceCommand(command) {
      if (!this.devControlDevice || this.sendingDevCommand) return;

      this.sendingDevCommand = true;
      this.devControlResult = '';
      const deviceName = this.devControlDevice.device_name || this.devControlDevice.box_id;

      try {
        const response = await this.request({
          url: `${this.normalizedBaseUrl}/mobile/device/command`,
          method: 'POST',
          header: { 'Content-Type': 'application/json' },
          data: {
            device_id: this.devControlDevice.box_id,
            command: command
          },
          timeout: 15000
        });

        const body = response.data || {};
        if (body.success) {
          const msg = body.result || '命令已发送';
          this.devControlResult = '✅ ' + msg;
          uni.showToast({ title: msg, icon: 'none', duration: 2000 });
          // 查询命令后自动刷新设备列表
          if (['get_status', 'get_sensor'].includes(command)) {
            this.fetchDevicesForControl();
          }
        } else {
          this.devControlResult = '❌ ' + (body.error || body.message || '命令执行失败');
          uni.showToast({ title: '命令发送失败', icon: 'none' });
        }
      } catch (error) {
        this.devControlResult = '❌ 网络错误: ' + (error.errMsg || error.message || '连接失败');
        uni.showToast({ title: '网络错误', icon: 'none' });
      } finally {
        this.sendingDevCommand = false;
        // 滚动到结果区域
        this.$nextTick(() => {
          uni.pageScrollTo({ selector: '.cmd-result', duration: 200 });
        });
      }
    },

    // 显示天气弹窗
    showWeatherModal() {
      this.showWeather = true;
      this.weatherError = '';
    },
    
    // 获取天气
    async fetchWeather() {
      if (!this.weatherCity.trim() || this.weatherLoading) return;
      
      this.weatherLoading = true;
      this.weatherError = '';
      
      try {
        const response = await this.request({
          url: `${this.normalizedBaseUrl}/mobile/weather`,
          method: 'GET',
          data: { city: this.weatherCity }
        });
        
        this.weatherData = response.data;
      } catch (error) {
        this.weatherError = '查询天气失败: ' + (error.errMsg || error.message || '网络错误');
      } finally {
        this.weatherLoading = false;
      }
    },
    
    // 发送消息
    async sendMessage() {
      const message = (this.draft || '').trim();
      if (!message || this.isSending) {
        return;
      }
      
      if (!this.normalizedBaseUrl) {
        this.showError('请先配置后端地址');
        return;
      }

      this.errorMessage = '';
      this.isSending = true;
      
      // 添加用户消息
      this.addMessage('user', message);
      this.draft = '';
      
      // 添加思考中消息
      this.addMessage('assistant', '', true);

      try {
        const response = await this.request({
          url: `${this.normalizedBaseUrl}/mobile/chat`,
          method: 'POST',
          header: {
            'Content-Type': 'application/json'
          },
          data: { message },
          timeout: 90000
        });
        
        const body = response.data || {};
        if (body.error) {
          throw new Error(body.error);
        }
        
        // 更新AI回复 - 重新构建数组确保响应式更新
        const lastIndex = this.messages.length - 1;
        const newMessages = [...this.messages];
        newMessages[lastIndex] = {
          ...newMessages[lastIndex],
          thinking: false,
          model: body.model_name || 'AI 模型'
        };
        this.messages = newMessages;
        
        await this.animateReply(this.messages[lastIndex], body.reply || '抱歉，我没有听清您说什么。');

        // [TTS模块] 自动朗读：打字动画结束后，若开启自动朗读则自动播放语音
        if (this.autoTTS && body.reply) {
          this.$nextTick(() => {
            this.playTTS(this.messages[this.messages.length - 1]);
          });
        }
        
      } catch (error) {
        // 更新错误状态 - 重新构建数组确保响应式更新
        const errorText = `请求失败：${(error && error.errMsg) || error.message || '网络错误'}`;
        const lastIndex = this.messages.length - 1;
        const newMessages = [...this.messages];
        newMessages[lastIndex] = {
          ...newMessages[lastIndex],
          thinking: false,
          displayText: errorText
        };
        this.messages = newMessages;
        this.showError('网络连接异常，请检查后端服务');
      } finally {
        this.isSending = false;
      }
    },
    
    // 添加消息
    addMessage(role, text, thinking = false) {
      const message = {
        id: this.nextMessageId++,
        role,
        text,
        displayText: text,
        thinking,
        model: '',
        time: this.formatTime()
      };
      // 使用响应式的方式添加消息
      this.messages = [...this.messages, message];
      this.$nextTick(() => {
        this.bumpScroll();
      });
      return message;
    },
    
    // 打字动画 - 优化响应速度
    async animateReply(message, fullText) {
      message.text = fullText;
      message.displayText = '';
      
      // 如果文本很短，直接显示，不做动画
      if (fullText.length <= 10) {
        message.displayText = fullText;
        this.messages = [...this.messages];
        this.$nextTick(() => {
          this.bumpScroll();
        });
        return;
      }
      
      // 对于较长文本，使用更快的打字速度
      const chars = Array.from(fullText);
      const batchSize = 3; // 每次添加多个字符
      
      for (let i = 0; i < chars.length; i += batchSize) {
        message.displayText += chars.slice(i, i + batchSize).join('');
        // 强制触发 Vue 更新
        this.messages = [...this.messages];
        this.$nextTick(() => {
          this.bumpScroll();
        });
        await new Promise(resolve => setTimeout(resolve, 10)); // 更快的速度
      }
    },
    
    // 滚动到底部
    bumpScroll() {
      this.$nextTick(() => {
        this.scrollTop = this.messages.length * 500;
      });
    },
    
    // 切换语音输入
    toggleVoiceInput() {
      if (this.recording) {
        this.stopVoiceRecognition();
      } else {
        this.startVoiceRecognition();
      }
    },

    // 开始语音识别（多平台方案）
    startVoiceRecognition() {
      // 在 App 中优先尝试 plus.speech，如果不可用则降级到 Web Speech API
      // eslint-disable-next-line no-undef
      if (typeof plus !== 'undefined' && plus.speech) {
        this.startAppVoiceRecognition();
      } else {
        this.startWebVoiceRecognition();
      }
    },

    // App 语音识别：录音 → 后端 ASR → plus.speech 降级
    startAppVoiceRecognition() {
      this.recording = true;
      this._recStopTimer = null;
      uni.showToast({ title: '录音中...点击🎤停止', icon: 'none' });

      // eslint-disable-next-line no-undef
      this._audioRecorder = plus.audio.getRecorder();
      this._audioRecorder.record(
        { format: 'wav', samplerate: '16000' },
        (recordPath) => {
          this._audioRecorder = null;
          this._readAudioAndASR(recordPath);
        },
        () => {
          this._audioRecorder = null;
          this.recording = false;
          this._fallbackSpeechRecognition();
        }
      );
    },

    // 读取录音文件并提交 ASR
    async _readAudioAndASR(recordPath) {
      try {
        // eslint-disable-next-line no-undef
        plus.io.resolveLocalFileSystemURL(recordPath, (entry) => {
          // eslint-disable-next-line no-undef
          const reader = new plus.io.FileReader();
          reader.readAsDataURL(entry);
          reader.onload = async (e) => {
            const base64 = e.target.result.split(',')[1] || e.target.result;
            await this._sendAudioToASR(base64);
          };
          reader.onerror = () => { this.recording = false; this._fallbackSpeechRecognition(); };
        }, () => { this.recording = false; this._fallbackSpeechRecognition(); });
      } catch (_) { this.recording = false; this._fallbackSpeechRecognition(); }
    },

    // 发送音频到后端 ASR
    async _sendAudioToASR(base64Audio) {
      try {
        const res = await this.request({
          url: `${this.normalizedBaseUrl}/mobile/asr`,
          method: 'POST',
          header: { 'Content-Type': 'application/json' },
          data: { audio: base64Audio, format: 'wav' },
          timeout: 60000
        });
        const body = res.data || {};
        if (body.success && body.text) {
          this.draft = body.text;
          uni.showToast({ title: '✅ ' + body.text, icon: 'none' });
        } else {
          uni.showToast({ title: '未识别到语音', icon: 'none' });
        }
        this.recording = false;
      } catch (e) {
        console.error('ASR 失败:', e);
        this.recording = false;
        this._fallbackSpeechRecognition();
      }
    },

    // 降级到 plus.speech 原生识别
    _fallbackSpeechRecognition() {
      uni.showToast({ title: '尝试原生语音识别...', icon: 'none' });
      // eslint-disable-next-line no-undef
      if (typeof plus !== 'undefined' && plus.speech) {
        try {
          // eslint-disable-next-line no-undef
          plus.speech.startRecognize(
            { lang: 'zh-CN', continuous: false },
            (result) => {
              const text = (Array.isArray(result) ? result[0] : result || '').trim();
              if (text) { this.draft = text; }
              uni.showToast({ title: text ? '✅ ' + text : '未识别到语音', icon: 'none' });
              this.recording = false;
            },
            () => { this.recording = false; uni.showToast({ title: '语音识别不可用', icon: 'none' }); }
          );
        } catch (_) { this.recording = false; uni.showToast({ title: '语音识别不可用', icon: 'none' }); }
      } else {
        this.recording = false;
        this.startWebVoiceRecognition();
      }
    },

    // H5 浏览器语音识别 (Web Speech API + 降级提示)
    async startWebVoiceRecognition() {
      // 先检查是不是 HTTPS 或 localhost（Web Speech API 要求安全上下文）
      const isSecure = window.isSecureContext;
      if (!isSecure) {
        uni.showModal({
          title: '安全上下文不足',
          content: '语音识别需要 HTTPS 或 localhost 环境。\n请在 Chrome 中通过 localhost 访问此页面。',
          showCancel: false
        });
        return;
      }

      const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (SpeechRecognition) {
        this._startSpeechRecognition(SpeechRecognition);
        return;
      }

      // 语音识别不可用（APK 无 Google 服务 或 浏览器不支持）
      uni.showModal({
        title: '语音识别不可用',
        content: '当前设备不支持语音识别。\n\n可能原因：\n1. APK 环境：手机缺少 Google 语音服务\n2. 浏览器：需要使用 Chrome\n\n建议直接输入文字。',
        showCancel: false,
        confirmText: '知道了'
      });
    },

    // 实际启动 Web Speech API 识别
    _startSpeechRecognition(SpeechRecognition) {
      try {
        const recognition = new SpeechRecognition();
        recognition.lang = 'zh-CN';
        recognition.continuous = false;
        recognition.interimResults = true;
        this._recognition = recognition;

        this.recording = true;
        uni.showToast({ title: '正在听...', icon: 'none' });

        recognition.onresult = (event) => {
          let transcript = '';
          for (let i = event.resultIndex; i < event.results.length; i++) {
            transcript += event.results[i][0].transcript;
          }
          this.draft = transcript;

          if (event.results[event.results.length - 1].isFinal) {
            uni.showToast({ title: '✅ ' + transcript, icon: 'none' });
          }
        };

        recognition.onerror = (event) => {
          console.error('语音识别错误:', event.error);
          this.recording = false;
          this._recognition = null;
          uni.showToast({
            title: event.error === 'not-allowed' ? '请允许麦克风权限' : '识别失败，请重试',
            icon: 'none'
          });
        };

        recognition.onend = () => {
          this.recording = false;
          this._recognition = null;
        };

        recognition.start();
      } catch (e) {
        console.error('语音识别初始化失败:', e);
        this.recording = false;
        this.showVoiceInputFallback();
      }
    },

    // 停止语音识别
    stopVoiceRecognition() {
      // 停止录音（App）
      if (this._audioRecorder) {
        try {
          // eslint-disable-next-line no-undef
          this._audioRecorder.stop();
        } catch (e) { /* ignore */ }
        this._audioRecorder = null;
      }

      // 停止 plus.speech 识别
      // eslint-disable-next-line no-undef
      if (typeof plus !== 'undefined' && plus.speech) {
        try {
          // eslint-disable-next-line no-undef
          plus.speech.stopRecognize();
        } catch (e) { /* ignore */ }
      }

      // 停止 Web Speech API
      if (this._recognition) {
        try { this._recognition.stop(); } catch (e) { /* ignore */ }
        this._recognition = null;
      }

      this.recording = false;
      uni.showToast({ title: '已停止', icon: 'none' });
    },
    
    // 语音识别不可用时的提示
    showVoiceInputFallback() {
      uni.showModal({
        title: '语音识别不可用',
        content: '当前环境不支持语音识别。\n\n建议：\n1. App 环境：确保已授予麦克风权限\n2. 浏览器：使用 Chrome 并允许麦克风\n3. 或者直接输入文字',
        showCancel: false,
        confirmText: '知道了'
      });
    },
    
    // 显示错误
    showError(text) {
      this.errorMessage = text;
      setTimeout(() => {
        this.errorMessage = '';
      }, 3000);
    },
    
    // 请求封装
    request(options) {
      return new Promise((resolve, reject) => {
        uni.request({
          ...options,
          success: resolve,
          fail: reject
        });
      });
    },
    
    // 格式化时间
    formatTime() {
      const now = new Date();
      const hours = String(now.getHours()).padStart(2, '0');
      const minutes = String(now.getMinutes()).padStart(2, '0');
      return `${hours}:${minutes}`;
    },
    
    // 加载更多（暂未实现）
    loadMore() {
      console.log('加载更多历史');
    },
    
    // ---- [TTS模块] 语音播报核心逻辑 ----
    // 使用 uni.createInnerAudioContext() 替代 new Audio()，确保 App 端兼容

    // 获取或创建音频播放器实例
    _getAudioPlayer() {
      if (!this._innerAudio) {
        this._innerAudio = uni.createInnerAudioContext();
        this._innerAudio.onEnded(() => {
          this._clearPlayingState();
        });
        this._innerAudio.onError(() => {
          this._clearPlayingState();
        });
      }
      return this._innerAudio;
    },

    // 清除播放状态
    _clearPlayingState() {
      if (this._playingMsgId !== null) {
        const msg = this.messages.find(m => m.id === this._playingMsgId);
        if (msg) {
          msg.playing = false;
          this.messages = [...this.messages];
        }
        this._playingMsgId = null;
      }
    },

    // 停止当前播放
    stopTTS() {
      const audio = this._innerAudio;
      if (audio) {
        try { audio.stop(); } catch (_) {}
        try { audio.seek(0); } catch (_) {}
      }
      this._clearPlayingState();
    },

    // 暂停播放
    pauseTTS() {
      const audio = this._innerAudio;
      if (audio && this._playingMsgId !== null) {
        try { audio.pause(); } catch (_) {}
        const msg = this.messages.find(m => m.id === this._playingMsgId);
        if (msg) {
          msg.playing = false;
          this.messages = [...this.messages];
        }
        this._playingMsgId = null;
      }
    },

    // 恢复播放（从暂停处继续）
    resumeTTS(msg) {
      const audio = this._innerAudio;
      if (audio && msg) {
        this._playingMsgId = msg.id;
        msg.playing = true;
        this.messages = [...this.messages];
        try { audio.play(); } catch (_) {}
      }
    },

    // TTS按钮点击：播放/暂停切换
    onTTSBtnClick(item) {
      if (item.playing) {
        // 正在播放 → 暂停
        this.pauseTTS();
      } else {
        // 如果有其他在播，先停掉
        if (this._playingMsgId !== null) {
          this.stopTTS();
        }
        this.playTTS(item);
      }
    },

    // TTS语音播放（核心方法）
    async playTTS(message) {
      const text = message.text || message.displayText;
      if (!text) {
        uni.showToast({ title: '没有可播放的内容', icon: 'none' });
        return;
      }

      // 先停掉之前的播放
      this.stopTTS();

      message.playing = true;
      this._playingMsgId = message.id;
      this.messages = [...this.messages];

      // 尝试后端 TTS
      try {
        const response = await this.request({
          url: `${this.normalizedBaseUrl}/mobile/tts`,
          method: 'POST',
          header: { 'Content-Type': 'application/json' },
          data: { text },
          timeout: 30000
        });
        const body = response.data || {};
        if (body.success && body.audio) {
          await this._playAudioBase64(body.audio);
          return;
        }
        // 有错误但不致命，静默降级
      } catch (_) { /* 后端 TTS 不可用，降级 */ }

      // 降级到浏览器/原生语音合成
      this._fallbackSpeech(text, message);
    },

    // 播放 base64 音频（uni-app 原生 API）
    _playAudioBase64(audioBase64) {
      return new Promise((resolve) => {
        const audio = this._getAudioPlayer();
        audio.src = `data:audio/mp3;base64,${audioBase64}`;
        audio.onEnded(() => { resolve(); });
        audio.onError(() => { resolve(); });
        audio.play();
      });
    },

    // 降级到 SpeechSynthesis
    _fallbackSpeech(text, message) {
      // #ifdef H5
      if (window.speechSynthesis) {
        try {
          window.speechSynthesis.cancel();
          const utterance = new SpeechSynthesisUtterance(text);
          utterance.lang = 'zh-CN';
          utterance.rate = 1.0;
          utterance.onend = () => { this._clearPlayingState(); };
          utterance.onerror = () => { this._clearPlayingState(); };
          window.speechSynthesis.speak(utterance);
          return;
        } catch (_) {}
      }
      // #endif
      // 都不可用时，清除状态并轻量提示
      this._clearPlayingState();
      uni.showToast({ title: '语音不可用', icon: 'none', duration: 1500 });
    },
    // ---- [TTS模块] END ----

    // 获取设备图标
    getHomeDeviceIcon(category) {
      const icons = { light: '💡', sensor: '🌡️', lock: '🔒', switch: '🔌', camera: '📷', speaker: '🔊' };
      return icons[category] || '📱';
    },

    // 获取首页设备列表
    async fetchHomeDevices() {
      try {
        const res = await this.request({
          url: `${this.normalizedBaseUrl}/mobile/devices`,
          method: 'GET',
          timeout: 10000
        });
        const body = res.data || {};
        if (body.success && body.devices) {
          this.homeDevices = body.devices.map(d => ({
            ...d,
            online_status: d.online_status || d.online || d.status === 'online'
          }));
        }
      } catch (_) { /* 静默失败 */ }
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
      // 重新获取数据
      this.fetchWeather();
      this.fetchHomeDevices();
      this.fetchDevicesForControl();
    },

    // 启动首页设备状态轮询（每8秒刷新）
    startHomePolling() {
      this.stopHomePolling();
      this.homePolling = true;
      this._homePollTimer = setInterval(() => {
        this.fetchHomeDevices();
      }, 8000);
    },

    // 停止首页设备状态轮询
    stopHomePolling() {
      if (this._homePollTimer) {
        clearInterval(this._homePollTimer);
        this._homePollTimer = null;
      }
      this.homePolling = false;
    },

    // [TTS模块] 切换自动朗读开关
    toggleAutoTTS() {
      this.autoTTS = !this.autoTTS;
      uni.setStorageSync(AUTO_TTS_KEY, this.autoTTS ? '1' : '0');
      uni.showToast({
        title: this.autoTTS ? '🔊 自动播报已开启' : '🔇 自动播报已关闭',
        icon: 'none',
        duration: 1200
      });
      // 关闭时停止当前播放
      if (!this.autoTTS && this._playingMsgId !== null) {
        this.stopTTS();
      }
    }
  },

  onLoad() {
    const savedUrl = uni.getStorageSync(STORAGE_KEY);
    if (savedUrl) this.baseUrl = savedUrl;
    // [TTS模块] 读取自动朗读设置
    const autoTTSSaved = uni.getStorageSync(AUTO_TTS_KEY);
    this.autoTTS = autoTTSSaved === '1';
    this.fetchWeather();
    this.fetchHomeDevices();
    this.startHomePolling();
  },

  onUnload() {
    // [TTS模块] 页面卸载时释放音频资源
    this.stopTTS();
    if (this._innerAudio) {
      this._innerAudio.destroy();
      this._innerAudio = null;
    }
    this.stopHomePolling();
  },

  onHide() {
    this.stopHomePolling();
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

.status-badge {
  background: rgba(255, 255, 255, 0.1);
  border-radius: 40rpx;
  padding: 12rpx 24rpx;
  display: flex;
  align-items: center;
  gap: 10rpx;
}

.status-dot {
  width: 12rpx;
  height: 12rpx;
  border-radius: 50%;
  background: #ff4444;
}

.status-badge.connected .status-dot {
  background: #44ff88;
  box-shadow: 0 0 10rpx #44ff88;
}

.status-text {
  color: #ffffff;
  font-size: 22rpx;
}

.setting-btn {
  width: 56rpx; height: 56rpx;
  border-radius: 50%;
  background: rgba(255,255,255,0.1);
  display: flex; align-items: center; justify-content: center;
}
.setting-btn:active { background: rgba(255,255,255,0.2); transform: scale(0.9); }
.setting-icon { font-size: 28rpx; }
/* [TTS模块] 自动朗读开启态 */
.auto-tts-on { background: rgba(68,187,102,0.3) !important; box-shadow: 0 0 12rpx rgba(68,187,102,0.5); }

/* 天气卡片 */
.weather-card {
  margin: 20rpx 30rpx 0;
  padding: 24rpx 30rpx;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  border-radius: 24rpx;
  display: flex;
  justify-content: space-between;
  align-items: center;
  box-shadow: 0 6rpx 24rpx rgba(102, 126, 234, 0.3);
}

.weather-card:active { transform: scale(0.98); }

.weather-card-left { display: flex; flex-direction: column; gap: 4rpx; }
.weather-card-city { color: rgba(255,255,255,0.8); font-size: 26rpx; }
.weather-card-temp { color: #fff; font-size: 64rpx; font-weight: 700; line-height: 1.1; }
.weather-card-right { display: flex; flex-direction: column; align-items: flex-end; gap: 8rpx; }
.weather-card-desc { color: rgba(255,255,255,0.9); font-size: 28rpx; }
.weather-card-meta { display: flex; gap: 16rpx; }
.weather-card-meta text { color: rgba(255,255,255,0.7); font-size: 22rpx; }

/* 设备运行状态 */
.device-status-bar {
  margin: 16rpx 30rpx 0;
  background: #ffffff;
  border-radius: 24rpx;
  padding: 20rpx;
  box-shadow: 0 4rpx 20rpx rgba(0,0,0,0.06);
}

.dsb-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16rpx;
}
.dsb-title { font-size: 28rpx; font-weight: 600; color: #1a1a2e; }
.dsb-live { font-size: 20rpx; color: #44bb66; font-weight: 500; margin-right: auto; margin-left: 12rpx; }
.dsb-badges { display: flex; gap: 8rpx; }
.dsb-badge {
  font-size: 20rpx; padding: 4rpx 12rpx; border-radius: 12rpx;
  background: #f0f0f0; color: #666;
}
.dsb-badge.online { background: rgba(68,187,102,0.15); color: #2d8a4e; }
.dsb-badge.offline { background: rgba(255,68,68,0.1); color: #cc3333; }

.dsb-device { background: #f8f9fb; border-radius: 16rpx; padding: 16rpx; }
.dsb-device-head { display: flex; align-items: center; gap: 10rpx; margin-bottom: 12rpx; }
.dsb-device-icon { font-size: 36rpx; }
.dsb-device-name { font-size: 28rpx; font-weight: 600; color: #1a1a2e; flex: 1; }
.dsb-device-status {
  font-size: 20rpx; padding: 4rpx 14rpx; border-radius: 16rpx;
  background: rgba(255,68,68,0.1); color: #cc3333;
}
.dsb-device-status.on { background: rgba(68,187,102,0.15); color: #2d8a4e; }

.dsb-fields {
  display: flex;
  flex-wrap: wrap;
  gap: 8rpx;
}
.dsb-field {
  display: inline-flex; align-items: center; gap: 4rpx;
  padding: 6rpx 14rpx; background: #ffffff;
  border-radius: 14rpx; box-shadow: 0 2rpx 8rpx rgba(0,0,0,0.04);
  flex-shrink: 0;
  white-space: nowrap;
}
.dsb-field-icon { font-size: 22rpx; flex-shrink: 0; }
.dsb-field-label { font-size: 20rpx; color: #999; flex-shrink: 0; }
.dsb-field-value { font-size: 22rpx; color: #666; font-weight: 600; overflow: hidden; text-overflow: ellipsis; }
.dsb-field-value.active { color: #44bb66; }

.dsb-empty { text-align: center; padding: 20rpx; color: #999; font-size: 24rpx; }
.dsb-more {
  text-align: center; padding-top: 12rpx; margin-top: 12rpx;
  border-top: 2rpx solid #f0f0f0; color: #667eea; font-size: 26rpx;
}

/* 快捷操作 */
.quick-actions {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 20rpx;
  padding: 24rpx 30rpx 20rpx;
  background: rgba(255, 255, 255, 0.9);
}

.quick-card {
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  border-radius: 28rpx;
  padding: 28rpx 16rpx;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12rpx;
  box-shadow: 0 8rpx 28rpx rgba(102, 126, 234, 0.25);
  transition: all 0.25s ease;
  position: relative;
  overflow: hidden;
}

.quick-card::after {
  content: '';
  position: absolute;
  top: 0; left: 0; right: 0; bottom: 0;
  background: linear-gradient(135deg, rgba(255,255,255,0.15) 0%, transparent 50%);
  pointer-events: none;
  border-radius: 28rpx;
}

.quick-card:nth-child(2) {
  background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%);
  box-shadow: 0 8rpx 28rpx rgba(245, 87, 108, 0.25);
}

.quick-card:nth-child(3) {
  background: linear-gradient(135deg, #4facfe 0%, #00f2fe 100%);
  box-shadow: 0 8rpx 28rpx rgba(79, 172, 254, 0.25);
}

.quick-card:active {
  transform: scale(0.92) translateY(4rpx);
}

.quick-icon {
  font-size: 48rpx;
  position: relative;
  z-index: 1;
}

.quick-title {
  color: #ffffff;
  font-size: 24rpx;
  font-weight: 600;
  position: relative;
  z-index: 1;
}

/* 消息容器 */
.messages-container {
  flex: 1;
  padding: 0 30rpx;
  min-height: 0;
}

.messages-list {
  padding: 20rpx 0;
}

/* 欢迎区域 */
.welcome-section {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 60rpx 20rpx;
}

.welcome-icon {
  font-size: 120rpx;
  margin-bottom: 24rpx;
}

.welcome-title {
  color: #1a1a2e;
  font-size: 36rpx;
  font-weight: 600;
  text-align: center;
  margin-bottom: 16rpx;
}

.welcome-desc {
  color: #666666;
  font-size: 28rpx;
  text-align: center;
  line-height: 1.6;
}

/* 消息项 */
.message-item {
  display: flex;
  gap: 16rpx;
  margin-bottom: 30rpx;
}

.message-item.user {
  flex-direction: row-reverse;
}

.message-avatar {
  width: 72rpx;
  height: 72rpx;
  border-radius: 50%;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.message-item.user .message-avatar {
  background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%);
}

.avatar-text {
  color: #ffffff;
  font-size: 28rpx;
  font-weight: 600;
}

.message-content {
  flex: 1;
  max-width: 75%;
}

.message-bubble {
  background: #ffffff;
  border-radius: 28rpx;
  border-top-left-radius: 8rpx;
  padding: 26rpx 30rpx;
  box-shadow: 0 6rpx 24rpx rgba(0, 0, 0, 0.06);
  border: 2rpx solid rgba(255, 255, 255, 0.8);
  backdrop-filter: blur(10px);
}

.message-item.user .message-bubble {
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  border-top-left-radius: 28rpx;
  border-top-right-radius: 8rpx;
  border: none;
  box-shadow: 0 6rpx 24rpx rgba(102, 126, 234, 0.25);
}

.thinking-text {
  color: #999999;
  font-size: 28rpx;
  font-style: italic;
}

.message-text {
  color: #1a1a2e;
  font-size: 30rpx;
  line-height: 1.6;
  white-space: pre-wrap;
}

.message-item.user .message-text {
  color: #ffffff;
}

.message-meta {
  display: flex;
  align-items: center;
  gap: 16rpx;
  margin-top: 12rpx;
  padding-left: 8rpx;
}

.model-name {
  color: #667eea;
  font-size: 22rpx;
  padding: 4rpx 12rpx;
  background: rgba(102, 126, 234, 0.1);
  border-radius: 8rpx;
}

.message-item.user .model-name {
  color: #f5576c;
  background: rgba(245, 87, 108, 0.1);
}

.message-time {
  color: #999999;
  font-size: 22rpx;
}

/* TTS语音播放按钮 */
.tts-btn {
  width: 48rpx;
  height: 48rpx;
  border-radius: 50%;
  background: rgba(102, 126, 234, 0.1);
  border: none;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.2s ease;
}

.tts-btn:active {
  transform: scale(0.9);
  background: rgba(102, 126, 234, 0.2);
}

/* [TTS模块] 播放中状态 - 脉冲动画 */
.tts-btn:has(.tts-icon) {
  animation: tts-pulse 1.2s ease-in-out infinite;
}

@keyframes tts-pulse {
  0%, 100% { background: rgba(102, 126, 234, 0.15); }
  50% { background: rgba(102, 126, 234, 0.35); box-shadow: 0 0 12rpx rgba(102, 126, 234, 0.4); }
}

.tts-icon {
  font-size: 28rpx;
}

/* 指令菜单（快捷指令标签） */
.quick-prompts {
  display: flex;
  flex-wrap: wrap;
  gap: 14rpx;
  padding: 12rpx 30rpx 6rpx;
  background: rgba(255, 255, 255, 0.9);
}

.prompt-chip {
  display: flex;
  align-items: center;
  gap: 8rpx;
  padding: 12rpx 22rpx;
  background: #f0f2f6;
  border: none;
  border-radius: 40rpx;
  transition: all 0.25s ease;
}

.prompt-chip:active {
  transform: scale(0.92);
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
}

.prompt-chip:active .prompt-icon,
.prompt-chip:active .prompt-text {
  color: #ffffff;
}

.prompt-icon {
  font-size: 26rpx;
}

.prompt-text {
  font-size: 24rpx;
  color: #444;
  font-weight: 500;
}

/* 输入区域 */
.input-section {
  background: rgba(255, 255, 255, 0.95);
  padding: 16rpx 30rpx 30rpx;
  border-top: none;
  box-shadow: 0 -8rpx 32rpx rgba(0, 0, 0, 0.06);
  backdrop-filter: blur(20px);
}

.input-wrapper {
  display: flex;
  gap: 12rpx;
  align-items: flex-end;
}

.input-box {
  flex: 1;
  background: #f0f2f6;
  border-radius: 36rpx;
  padding: 18rpx 28rpx;
  font-size: 28rpx;
  line-height: 1.5;
  min-height: 72rpx;
  max-height: 144rpx;
  border: 2rpx solid transparent;
  transition: all 0.25s ease;
}

.input-box:focus {
  background: #ffffff;
  border-color: #667eea;
  box-shadow: 0 0 0 6rpx rgba(102, 126, 234, 0.1);
}

.input-actions {
  display: flex;
  gap: 12rpx;
  flex-shrink: 0;
}

.action-btn {
  width: 80rpx;
  height: 80rpx;
  border-radius: 50%;
  background: #f0f2f6;
  display: flex;
  align-items: center;
  justify-content: center;
  border: none;
  transition: all 0.25s ease;
  box-shadow: 0 2rpx 8rpx rgba(0, 0, 0, 0.04);
}

.action-btn:active {
  transform: scale(0.88);
  background: #e4e6ea;
}

.action-btn.active {
  background: linear-gradient(135deg, #ff4444 0%, #ff6b6b 100%);
  animation: pulse 1.5s infinite;
  box-shadow: 0 0 20rpx rgba(255, 68, 68, 0.5);
}

@keyframes pulse {
  0% { box-shadow: 0 0 0 0 rgba(255, 68, 68, 0.7); }
  70% { box-shadow: 0 0 0 20rpx rgba(255, 68, 68, 0); }
  100% { box-shadow: 0 0 0 0 rgba(255, 68, 68, 0); }
}

.action-btn[disabled] {
  opacity: 0.5;
}

.btn-icon {
  font-size: 36rpx;
}

/* 错误提示 */
.error-toast {
  display: flex;
  align-items: center;
  gap: 12rpx;
  margin-top: 16rpx;
  padding: 16rpx 24rpx;
  background: rgba(255, 68, 68, 0.1);
  border: 2rpx solid rgba(255, 68, 68, 0.2);
  border-radius: 16rpx;
}

.error-icon {
  font-size: 32rpx;
}

.error-text {
  color: #ff4444;
  font-size: 26rpx;
  flex: 1;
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

.weather-modal {
  max-width: 600rpx;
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

/* 天气查询样式 */
.search-section {
  display: flex;
  gap: 16rpx;
  margin-bottom: 24rpx;
}

.city-input {
  flex: 1;
  padding: 20rpx 24rpx;
  border-radius: 20rpx;
  background: #f5f7fa;
  border: 2rpx solid transparent;
  font-size: 28rpx;
}

.city-input:focus {
  background: #ffffff;
  border-color: #667eea;
}

.search-button {
  padding: 0 32rpx;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: #ffffff;
  border: none;
  border-radius: 20rpx;
  font-size: 28rpx;
  font-weight: 500;
}

.search-button[disabled] {
  opacity: 0.6;
}

.error-display {
  padding: 20rpx;
  background: rgba(255, 68, 68, 0.1);
  border: 2rpx solid rgba(255, 68, 68, 0.2);
  border-radius: 16rpx;
  color: #ff4444;
  font-size: 26rpx;
  margin-bottom: 20rpx;
}

.weather-display {
  padding: 30rpx;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  border-radius: 24rpx;
}

.weather-main {
  display: flex;
  flex-direction: column;
  align-items: center;
  margin-bottom: 30rpx;
}

.city-name {
  color: rgba(255, 255, 255, 0.9);
  font-size: 28rpx;
  margin-bottom: 12rpx;
}

.temperature {
  color: #ffffff;
  font-size: 88rpx;
  font-weight: 700;
  line-height: 1.1;
  margin-bottom: 8rpx;
}

.weather-desc {
  color: rgba(255, 255, 255, 0.85);
  font-size: 30rpx;
}

.weather-details {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 16rpx;
}

.detail-item {
  background: rgba(255, 255, 255, 0.15);
  border-radius: 16rpx;
  padding: 20rpx;
  display: flex;
  flex-direction: column;
  align-items: center;
}

.detail-label {
  color: rgba(255, 255, 255, 0.8);
  font-size: 24rpx;
  margin-bottom: 8rpx;
}

.detail-value {
  color: #ffffff;
  font-size: 30rpx;
  font-weight: 600;
}

/* 设备控制弹窗 */
.control-modal {
  max-width: 650rpx;
}

.dev-info {
  background: linear-gradient(135deg, rgba(102, 126, 234, 0.1) 0%, rgba(118, 75, 162, 0.1) 100%);
  border-radius: 20rpx;
  padding: 24rpx;
  margin-bottom: 24rpx;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12rpx;
}

.dev-info-name {
  font-size: 30rpx;
  font-weight: 600;
  color: #1a1a2e;
  width: 100%;
  margin-bottom: 4rpx;
}

.dev-info-id {
  font-size: 24rpx;
  color: #666666;
  flex: 1;
}

.dev-info-status {
  font-size: 22rpx;
  color: #ff4444;
  padding: 6rpx 16rpx;
  border-radius: 20rpx;
  background: rgba(255, 68, 68, 0.1);
}

.dev-info-status.online {
  color: #44bb66;
  background: rgba(68, 187, 102, 0.1);
}

.empty-device-hint {
  text-align: center;
  padding: 60rpx 20rpx;
  color: #999999;
  font-size: 28rpx;
}

/* 命令组 */
.cmd-groups {
  display: flex;
  flex-direction: column;
  gap: 24rpx;
}

.cmd-group {
  background: #f8f9fb;
  border-radius: 20rpx;
  padding: 20rpx;
}

.cmd-group-title {
  display: block;
  font-size: 26rpx;
  font-weight: 600;
  color: #1a1a2e;
  margin-bottom: 16rpx;
}

.cmd-group-list {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 12rpx;
}

.cmd-btn {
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

.cmd-btn:active {
  transform: scale(0.95);
  box-shadow: 0 2rpx 4rpx rgba(0, 0, 0, 0.1);
}

.cmd-btn.sending {
  opacity: 0.6;
}

.cmd-btn-label {
  font-size: 26rpx;
  font-weight: 500;
  color: #1a1a2e;
}

.cmd-btn-code {
  font-size: 20rpx;
  color: #667eea;
  font-family: monospace;
}

.offline-hint {
  text-align: center;
  padding: 40rpx 20rpx;
  color: #ff4444;
  font-size: 28rpx;
}

/* 执行结果 */
.cmd-result {
  margin-top: 24rpx;
}

.cmd-result-title {
  display: block;
  font-size: 24rpx;
  font-weight: 600;
  color: #1a1a2e;
  margin-bottom: 12rpx;
}

.cmd-result-box {
  background: #1a1a2e;
  border-radius: 16rpx;
  padding: 20rpx;
  min-height: 60rpx;
}

.cmd-result-text {
  color: #44ff88;
  font-size: 26rpx;
  line-height: 1.6;
  font-family: monospace;
}
</style>
