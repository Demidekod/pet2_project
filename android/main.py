import os
import json
import time
from pathlib import Path

from kivy.app import App
from kivy.clock import Clock
from kivy.logger import Logger
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.textinput import TextInput
from kivy.uix.slider import Slider
from kivy.uix.switch import Switch
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.tabbedpanel import TabbedPanel, TabbedPanelItem
from kivy.uix.gridlayout import GridLayout
from kivy.utils import platform

from config import config
from service.monitor_service import MonitorService


class StatusTab(BoxLayout):
    def __init__(self, app, **kwargs):
        super().__init__(**kwargs)
        self.orientation = 'vertical'
        self.padding = 20
        self.spacing = 15
        self.app = app
        self.service = app.service

        # Title
        self.add_widget(Label(
            text='PET MONITOR',
            font_size=28,
            size_hint_y=None,
            height=60,
            bold=True
        ))

        # Status
        self.status_label = Label(
            text='Status: STOPPED',
            font_size=20,
            size_hint_y=None,
            height=50,
            color=(1, 0.5, 0.5, 1)
        )
        self.add_widget(self.status_label)

        # Sound level
        self.db_label = Label(
            text='Sound Level: -- dB',
            font_size=24,
            size_hint_y=None,
            height=50,
            color=(0.5, 1, 0.5, 1)
        )
        self.add_widget(self.db_label)

        # Threshold
        self.threshold_label = Label(
            text=f'Threshold: {config.get("sound_threshold_db", -35)} dB',
            font_size=18,
            size_hint_y=None,
            height=40
        )
        self.add_widget(self.threshold_label)

        # Server
        self.server_label = Label(
            text='Server: DISCONNECTED',
            font_size=16,
            size_hint_y=None,
            height=35,
            color=(0.8, 0.8, 0.8, 1)
        )
        self.add_widget(self.server_label)

        # Last alarm
        self.alarm_label = Label(
            text='Last Alarm: Never',
            font_size=16,
            size_hint_y=None,
            height=35,
            color=(0.8, 0.8, 0.8, 1)
        )
        self.add_widget(self.alarm_label)

        # Alarm count
        self.count_label = Label(
            text='Alarms: 0',
            font_size=16,
            size_hint_y=None,
            height=35,
            color=(0.8, 0.8, 0.8, 1)
        )
        self.add_widget(self.count_label)

        # Buttons
        btn_layout = GridLayout(cols=2, size_hint_y=None, height=60, spacing=10)
        start_btn = Button(text='START MONITORING', font_size=16)
        start_btn.bind(on_press=self.on_start)
        stop_btn = Button(text='STOP MONITORING', font_size=16)
        stop_btn.bind(on_press=self.on_stop)
        btn_layout.add_widget(start_btn)
        btn_layout.add_widget(stop_btn)
        self.add_widget(btn_layout)

        # Test buttons
        test_layout = GridLayout(cols=2, size_hint_y=None, height=60, spacing=10)
        test_alarm_btn = Button(text='TEST ALARM', font_size=14)
        test_alarm_btn.bind(on_press=self.on_test_alarm)
        test_cam_btn = Button(text='TEST CAMERA', font_size=14)
        test_cam_btn.bind(on_press=self.on_test_camera)
        test_srv_btn = Button(text='TEST SERVER', font_size=14)
        test_srv_btn.bind(on_press=self.on_test_server)
        test_layout.add_widget(test_alarm_btn)
        test_layout.add_widget(test_cam_btn)
        test_layout.add_widget(test_srv_btn)
        self.add_widget(test_layout)

        # Log
        self.add_widget(Label(text='Log:', size_hint_y=None, height=30))
        self.log_view = TextInput(
            readonly=True,
            multiline=True,
            size_hint_y=1,
            background_color=(0.1, 0.1, 0.1, 1),
            foreground_color=(0, 1, 0, 1),
            font_size=12
        )
        self.add_widget(self.log_view)

        # Start update timer
        Clock.schedule_interval(self.update_ui, 0.5)

    def on_start(self, instance):
        if self.service.start():
            self.log('Monitoring started')
        else:
            self.show_popup('Error', 'Failed to start monitoring')

    def on_stop(self, instance):
        self.service.stop()
        self.log('Monitoring stopped')

    def on_test_alarm(self, instance):
        self.service.test_alarm()
        self.log('Test alarm triggered')

    def on_test_camera(self, instance):
        path = self.service.test_camera()
        if path:
            self.log(f'Test photo: {path}')
            self.show_popup('Test Camera', f'Photo saved: {path}')
        else:
            self.show_popup('Error', 'Camera test failed')

    def on_test_server(self, instance):
        self.log('Testing server connection...')
        success, msg = self.service.api.test_connection()
        if success:
            self.log(f'Server OK: {msg}')
            self.show_popup('Server Test', f'Connected: {msg}')
        else:
            self.log(f'Server failed: {msg}')
            self.show_popup('Server Test', f'Failed: {msg}')

    def update_ui(self, dt):
        if not self.service:
            return

        status = self.service.get_status()

        # Sound level
        db = status['current_db']
        self.db_label.text = f'Sound Level: {db:.1f} dB'
        threshold = status['threshold_db']
        if db > threshold:
            self.db_label.color = (1, 0.3, 0.3, 1)
        else:
            self.db_label.color = (0.3, 1, 0.3, 1)

        # Status
        if status['monitoring']:
            self.status_label.text = 'Status: RUNNING'
            self.status_label.color = (0.3, 1, 0.3, 1)
        else:
            self.status_label.text = 'Status: STOPPED'
            self.status_label.color = (1, 0.5, 0.5, 1)

        # Server
        if status['ws_connected']:
            self.server_label.text = 'Server: CONNECTED'
            self.server_label.color = (0.3, 1, 0.3, 1)
        else:
            self.server_label.text = 'Server: DISCONNECTED'
            self.server_label.color = (1, 0.5, 0.5, 1)

        # Alarm
        self.count_label.text = f'Alarms: {status["alarm_count"]}'
        if status['last_alarm_ago']:
            self.alarm_label.text = f'Last Alarm: {status["last_alarm_ago"]:.0f}s ago'

    def log(self, message):
        timestamp = time.strftime('%H:%M:%S')
        self.log_view.text += f'[{timestamp}] {message}\n'
        lines = self.log_view.text.split('\n')
        if len(lines) > 100:
            self.log_view.text = '\n'.join(lines[-100:])

    def show_popup(self, title, message):
        popup = Popup(title=title, content=Label(text=message), size_hint=(0.8, 0.4))
        popup.open()


class ConfigTab(BoxLayout):
    def __init__(self, app, **kwargs):
        super().__init__(**kwargs)
        self.orientation = 'vertical'
        self.padding = 20
        self.spacing = 15
        self.app = app
        self.build_ui()
        self.load_config()

    def build_ui(self):
        scroll = ScrollView()
        content = BoxLayout(orientation='vertical', size_hint_y=None, spacing=10, padding=10)
        content.bind(minimum_height=content.setter('height'))

        # VPS URL
        content.add_widget(Label(text='VPS URL:', size_hint_y=None, height=30))
        self.vps_url = TextInput(text='', multiline=False, size_hint_y=None, height=45)
        content.add_widget(self.vps_url)

        # Device ID
        content.add_widget(Label(text='Device ID:', size_hint_y=None, height=30))
        self.device_id = TextInput(text='', multiline=False, size_hint_y=None, height=45)
        content.add_widget(self.device_id)

        # Device Token
        content.add_widget(Label(text='Device Token:', size_hint_y=None, height=30))
        self.device_token = TextInput(text='', multiline=False, size_hint_y=None, height=45, password=True)
        content.add_widget(self.device_token)

        # Threshold
        content.add_widget(Label(text='Sound Threshold (dB):', size_hint_y=None, height=30))
        self.threshold_slider = Slider(min=-80, max=-10, value=-35, step=1, size_hint_y=None, height=50)
        self.threshold_label = Label(text='Threshold: -35 dB', size_hint_y=None, height=30)
        self.threshold_slider.bind(value=self.on_threshold_change)
        content.add_widget(self.threshold_slider)
        content.add_widget(self.threshold_label)

        # Cooldown
        content.add_widget(Label(text='Cooldown (seconds):', size_hint_y=None, height=30))
        self.cooldown_slider = Slider(min=5, max=300, value=30, step=5, size_hint_y=None, height=50)
        self.cooldown_label = Label(text='Cooldown: 30s', size_hint_y=None, height=30)
        self.cooldown_slider.bind(value=self.on_cooldown_change)
        content.add_widget(self.cooldown_slider)
        content.add_widget(self.cooldown_label)

        # Min Duration
        content.add_widget(Label(text='Min Duration (ms):', size_hint_y=None, height=30))
        self.duration_slider = Slider(min=100, max=5000, value=1000, step=100, size_hint_y=None, height=50)
        self.duration_label = Label(text='Min Duration: 1000ms', size_hint_y=None, height=30)
        self.duration_slider.bind(value=self.on_duration_change)
        content.add_widget(self.duration_slider)
        content.add_widget(self.duration_label)

        # Hysteresis
        content.add_widget(Label(text='Hysteresis (dB):', size_hint_y=None, height=30))
        self.hyst_slider = Slider(min=1, max=10, value=3, step=1, size_hint_y=None, height=50)
        self.hyst_label = Label(text='Hysteresis: 3 dB', size_hint_y=None, height=30)
        self.hyst_slider.bind(value=self.on_hyst_change)
        content.add_widget(self.hyst_slider)
        content.add_widget(self.hyst_label)

        # Photo settings
        content.add_widget(Label(text='Photo Count:', size_hint_y=None, height=30))
        self.photo_count = TextInput(text='3', multiline=False, size_hint_y=None, height=45, input_filter='int')
        content.add_widget(self.photo_count)

        content.add_widget(Label(text='Photo Delay (ms):', size_hint_y=None, height=30))
        self.photo_delay = TextInput(text='1000', multiline=False, size_hint_y=None, height=45, input_filter='int')
        content.add_widget(self.photo_delay)

        content.add_widget(Label(text='Photo Quality (1-100):', size_hint_y=None, height=30))
        self.photo_quality = TextInput(text='80', multiline=False, size_hint_y=None, height=45, input_filter='int')
        content.add_widget(self.photo_quality)

        # Camera ID
        content.add_widget(Label(text='Camera ID (0=back, 1=front):', size_hint_y=None, height=30))
        self.camera_id = TextInput(text='0', multiline=False, size_hint_y=None, height=45, input_filter='int')
        content.add_widget(self.camera_id)

        # Verify SSL
        content.add_widget(Label(text='Verify SSL:', size_hint_y=None, height=30))
        self.verify_ssl = Switch(active=False, size_hint_y=None, height=50)
        content.add_widget(self.verify_ssl)

        # Save button
        save_btn = Button(text='SAVE CONFIGURATION', size_hint_y=None, height=50, font_size=16)
        save_btn.bind(on_press=self.save_config)
        content.add_widget(save_btn)

        scroll.add_widget(content)
        self.add_widget(scroll)

    def on_threshold_change(self, instance, value):
        self.threshold_label.text = f'Threshold: {int(value)} dB'

    def on_cooldown_change(self, instance, value):
        self.cooldown_label.text = f'Cooldown: {int(value)}s'

    def on_duration_change(self, instance, value):
        self.duration_label.text = f'Min Duration: {int(value)}ms'

    def on_hyst_change(self, instance, value):
        self.hyst_label.text = f'Hysteresis: {int(value)} dB'

    def load_config(self):
        self.vps_url.text = config.get('vps_url', '')
        self.device_id.text = config.get('device_id', 'pet-tablet-001')
        self.device_token.text = config.get('device_token', '')
        self.threshold_slider.value = config.get('sound_threshold_db', -35)
        self.cooldown_slider.value = config.get('cooldown_seconds', 30)
        self.duration_slider.value = config.get('min_duration_ms', 1000)
        self.hyst_slider.value = config.get('hysteresis_db', 3)
        self.photo_count.text = str(config.get('photo_count', 3))
        self.photo_delay.text = str(config.get('photo_delay_ms', 1000))
        self.photo_quality.text = str(config.get('photo_quality', 80))
        self.camera_id.text = str(config.get('camera_id', 0))
        self.verify_ssl.active = config.get('verify_ssl', False)

    def save_config(self, instance):
        config.set('vps_url', self.vps_url.text.strip())
        config.set('device_id', self.device_id.text.strip())
        config.set('device_token', self.device_token.text.strip())
        config.set('sound_threshold_db', self.threshold_slider.value)
        config.set('cooldown_seconds', self.cooldown_slider.value)
        config.set('min_duration_ms', int(self.duration_slider.value))
        config.set('hysteresis_db', self.hyst_slider.value)
        config.set('photo_count', int(self.photo_count.text or 3))
        config.set('photo_delay_ms', int(self.photo_delay.text or 1000))
        config.set('photo_quality', int(self.photo_quality.text or 80))
        config.set('camera_id', int(self.camera_id.text or 0))
        config.set('verify_ssl', self.verify_ssl.active)
        config.save()

        # Update service if running
        if self.app.service and self.app.service.detector:
            self.app.service.detector.set_threshold(self.threshold_slider.value)
            self.app.service.detector.set_cooldown(self.cooldown_slider.value)
            self.app.service.detector.set_min_duration(int(self.duration_slider.value))
            self.app.service.detector.set_hysteresis(self.hyst_slider.value)

        self.app.log('Configuration saved')
        self.show_popup('Saved', 'Configuration saved successfully')

    def show_popup(self, title, message):
        popup = Popup(title=title, content=Label(text=message), size_hint=(0.8, 0.4))
        popup.open()


class PetMonitorApp(App):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.service = None

    def build(self):
        self.title = 'Pet Monitor'

        # Main tabbed panel
        tabs = TabbedPanel(do_default_tab=False)

        # Status tab
        status_tab = TabbedPanelItem(text='Status')
        status_tab.add_widget(StatusTab(self))
        tabs.add_widget(status_tab)

        # Config tab
        config_tab = TabbedPanelItem(text='Settings')
        config_tab.add_widget(ConfigTab(self))
        tabs.add_widget(config_tab)

        return tabs

    def on_start(self):
        Logger.info('PetMonitorApp: Started')
        if platform == 'android':
            self.request_permissions()

        # Create service
        self.service = MonitorService(config)
        Logger.info('PetMonitorApp: Service created')

    def request_permissions(self):
        from android.permissions import request_permissions, Permission
        request_permissions([
            Permission.RECORD_AUDIO,
            Permission.CAMERA,
            Permission.INTERNET,
            Permission.WAKE_LOCK,
            Permission.FOREGROUND_SERVICE,
            Permission.FOREGROUND_SERVICE_MICROPHONE,
            Permission.FOREGROUND_SERVICE_CAMERA,
            Permission.RECEIVE_BOOT_COMPLETED,
            Permission.POST_NOTIFICATIONS,
            Permission.REQUEST_IGNORE_BATTERY_OPTIMIZATIONS,
        ])

    def log(self, message):
        # This will be called from other threads via Clock
        pass

    def on_stop(self):
        if self.service:
            self.service.stop()
        Logger.info('PetMonitorApp: Stopped')


if __name__ == '__main__':
    PetMonitorApp().run()