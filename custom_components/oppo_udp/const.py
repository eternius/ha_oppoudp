"""Constants for the Oppo UDP-20x integration."""

from homeassistant.components.media_player import DOMAIN as MEDIA_PLAYER_DOMAIN
from homeassistant.components.remote import DOMAIN as REMOTE_DOMAIN

DOMAIN = "oppo_udp"
DEFAULT_PORT = 23

ASYNC_TIMEOUT = 30
MIN_RETRY_DELAY = 15
MAX_RETRY_DELAY = 1800
RETRY_OFFLINE_COUNT = 5

PLATFORMS = [MEDIA_PLAYER_DOMAIN, REMOTE_DOMAIN]

SIGNAL_CONNECTED = "oppo_udp_connected"
SIGNAL_DISCONNECTED = "oppo_udp_disconnected"
SIGNAL_CLIENT_CREATED = "oppo_udp_client_created"

# Attribute constants
ATTR_DEVICE_HDMI_MODE = "hdmi_mode"
ATTR_DEVICE_HDR_SETTING = "hdr_setting"
ATTR_DEVICE_ZOOM_MODE = "zoom_mode"
ATTR_DEVICE_DISC_TYPE = "disc_type"
ATTR_DEVICE_CDDB_ID = "cddb_id"
ATTR_DEVICE_SUBTITLE_SHIFT = "subtitle_shift"
ATTR_DEVICE_OSD_POSITION = "osd_position"
ATTR_PLAYBACK_TRACK_NAME = "track_name"
ATTR_PLAYBACK_TRACK_ALBUM = "track_album"
ATTR_PLAYBACK_TRACK_PERFORMER = "track_performer"
ATTR_PLAYBACK_TRACK = "track"
ATTR_PLAYBACK_TRACK_TOTAL = "track_total"
ATTR_PLAYBACK_CHAPTER = "chapter"
ATTR_PLAYBACK_CHAPTER_TOTAL = "chapter_total"
ATTR_PLAYBACK_TRACK_ELAPSED_TIME = "track_elapsed_time"
ATTR_PLAYBACK_TRACK_REMAINING_TIME = "track_remaining_time"
ATTR_PLAYBACK_TRACK_DURATION = "track_duration"
ATTR_PLAYBACK_CHAPTER_ELAPSED_TIME = "chapter_elapsed_time"
ATTR_PLAYBACK_CHAPTER_REMAINING_TIME = "chapter_remaining_time"
ATTR_PLAYBACK_CHAPTER_DURATION = "chapter_duration"
ATTR_PLAYBACK_TOTAL_ELAPSED_TIME = "total_elapsed_time"
ATTR_PLAYBACK_TOTAL_REMAINING_TIME = "total_remaining_time"
ATTR_PLAYBACK_TOTAL_DURATION = "total_duration"
ATTR_PLAYBACK_AUDIO_TYPE = "audio_type"
ATTR_PLAYBACK_SUBTITLE_TYPE = "subtitle_type"
ATTR_PLAYBACK_ASPECT_RATIO = "aspect_ratio"
ATTR_PLAYBACK_REPEAT_MODE = "repeat_mode"
ATTR_PLAYBACK_VIDEO_3D_STATUS = "video_3d_status"
ATTR_PLAYBACK_VIDEO_HDR_STATUS = "video_hdr_status"
ATTR_PLAYBACK_MEDIA_FILE_FORMAT = "media_file_format"
ATTR_PLAYBACK_MEDIA_FILE_NAME = "media_file_name"