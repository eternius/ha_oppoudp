"""Support for Oppo UDP-20x media player."""
from datetime import timedelta
from string import Template
from typing import Optional
import logging
import musicbrainzngs

from homeassistant.components.media_player import MediaPlayerEntity, MediaPlayerDeviceClass

from homeassistant.components.media_player.const import (
    MediaPlayerEntityFeature,
    MediaType,
    MediaPlayerState,
    RepeatMode,
)

from homeassistant.const import CONF_HOST
from homeassistant.core import callback
import homeassistant.util.dt as dt_util

from oppoudpsdk import EVENT_DEVICE_STATE_UPDATED, EVENT_DISC_ID_CHANGED
from oppoudpsdk import OppoClient, OppoDevice, OppoPlaybackStatus, OppoRemoteCode
from oppoudpsdk import SetInputSource, SetRepeatMode, SetSearchMode
from oppoudpsdk import DiscType, PlayStatus, RepeatMode as OppoRepeatMode, PowerStatus

from .entity import OppoUdpEntity
from .const import (
    DOMAIN,
    ATTR_DEVICE_HDMI_MODE,
    ATTR_DEVICE_HDR_SETTING,
    ATTR_DEVICE_ZOOM_MODE,
    ATTR_DEVICE_DISC_TYPE,
    ATTR_DEVICE_CDDB_ID,
    ATTR_DEVICE_SUBTITLE_SHIFT,
    ATTR_DEVICE_OSD_POSITION,
    ATTR_PLAYBACK_TRACK_NAME,
    ATTR_PLAYBACK_TRACK_ALBUM,
    ATTR_PLAYBACK_TRACK_PERFORMER,
    ATTR_PLAYBACK_TRACK,
    ATTR_PLAYBACK_TRACK_TOTAL,
    ATTR_PLAYBACK_CHAPTER,
    ATTR_PLAYBACK_CHAPTER_TOTAL,
    ATTR_PLAYBACK_TRACK_ELAPSED_TIME,
    ATTR_PLAYBACK_TRACK_REMAINING_TIME,
    ATTR_PLAYBACK_TRACK_DURATION,
    ATTR_PLAYBACK_CHAPTER_ELAPSED_TIME,
    ATTR_PLAYBACK_CHAPTER_REMAINING_TIME,
    ATTR_PLAYBACK_CHAPTER_DURATION,
    ATTR_PLAYBACK_TOTAL_ELAPSED_TIME,
    ATTR_PLAYBACK_TOTAL_REMAINING_TIME,
    ATTR_PLAYBACK_TOTAL_DURATION,
    ATTR_PLAYBACK_AUDIO_TYPE,
    ATTR_PLAYBACK_SUBTITLE_TYPE,
    ATTR_PLAYBACK_ASPECT_RATIO,
    ATTR_PLAYBACK_REPEAT_MODE,
    ATTR_PLAYBACK_VIDEO_3D_STATUS,
    ATTR_PLAYBACK_VIDEO_HDR_STATUS,
    ATTR_PLAYBACK_MEDIA_FILE_FORMAT,
    ATTR_PLAYBACK_MEDIA_FILE_NAME,
)
from .musicbrainz import async_musicbrainz_get_info, MusicBrainzInfo

_LOGGER = logging.getLogger(__name__)

# Initialize MusicBrainz at module level
musicbrainzngs.set_useragent(
    "Python HA OppoUDP Integration",
    "0.1.20",
    "(https://github.com/simbaja/ha_oppoudp)"
)

PARALLEL_UPDATES = 0

async def async_setup_entry(hass, config_entry, async_add_entities):
    """Load Oppo UDP media player based on a config entry."""
    host = config_entry.data[CONF_HOST]
    manager = hass.data[DOMAIN][config_entry.entry_id]
    async_add_entities([OppoUdpMediaPlayer(host, DOMAIN, config_entry.entry_id, manager)])

class DeltaTemplate(Template):
    delimiter = "%"

def strfdelta(tdelta, fmt):
    d = {"D": tdelta.days}
    hours, rem = divmod(tdelta.seconds, 3600)
    minutes, seconds = divmod(rem, 60)
    d["H"] = '{:02d}'.format(hours)
    d["M"] = '{:02d}'.format(minutes)
    d["S"] = '{:02d}'.format(seconds)
    t = DeltaTemplate(fmt)
    return t.substitute(**d)

class OppoUdpMediaPlayer(OppoUdpEntity, MediaPlayerEntity):
    """Representation of an Oppo UDP media player."""

    # Mapping of disc types to media types
    DISC_TYPE_TO_MEDIA_TYPE = {
        DiscType.BLURAY: MediaType.VIDEO,
        DiscType.UHD_BLURAY: MediaType.VIDEO,
        DiscType.DVD_VIDEO: MediaType.VIDEO,
        DiscType.VCD2: MediaType.VIDEO,
        DiscType.SVCD: MediaType.VIDEO,
        DiscType.DVD_AUDIO: MediaType.MUSIC,
        DiscType.SACD: MediaType.MUSIC,
        DiscType.CDDA: MediaType.MUSIC,
    }

    # Mapping of disc types to friendly names
    DISC_TYPE_NAMES = {
        DiscType.BLURAY: "Blu-ray Disc",
        DiscType.UHD_BLURAY: "UHD Blu-ray Disc",
        DiscType.DVD_VIDEO: "DVD",
        DiscType.VCD2: "Video CD",
        DiscType.SVCD: "Super Video CD",
        DiscType.NONE: "No Disc",
    }

    # Mapping of Oppo repeat modes to HA repeat modes
    REPEAT_MODE_MAPPING = {
        OppoRepeatMode.REPEAT_ALL: RepeatMode.ALL,
        OppoRepeatMode.REPEAT_TITLE: RepeatMode.ONE,
        OppoRepeatMode.REPEAT_CHAPTER: RepeatMode.ONE,
        OppoRepeatMode.REPEAT_ONE: RepeatMode.ONE,
        OppoRepeatMode.SHUFFLE: RepeatMode.OFF,
        OppoRepeatMode.RANDOM: RepeatMode.OFF,
        OppoRepeatMode.OFF: RepeatMode.OFF,
    }

    def __init__(self, host, name, identifier, manager, **kwargs):
        """Initialize the Oppo UDP media player."""
        super().__init__(host, name, identifier, manager, **kwargs)
        self._musicbrainz_info: Optional[MusicBrainzInfo] = None

    @property
    def musicbrainz_info(self) -> MusicBrainzInfo:
        return self._musicbrainz_info

    @callback
    def async_client_created(self, client: OppoClient):
        """Handle when a new client is created (due to reconnections)."""
        client.add_event_handler(EVENT_DEVICE_STATE_UPDATED, self._on_device_state_updated)
        client.add_event_handler(EVENT_DISC_ID_CHANGED, self._on_disc_id_changed)

    async def _on_device_state_updated(self, device: OppoDevice):
        """Handle a device state update event"""        
        self.schedule_update_ha_state()

    async def _on_disc_id_changed(self, device: OppoDevice):
        """Handle when the disc id changes"""
        if device.cddb_id:
            self._musicbrainz_info = await async_musicbrainz_get_info(device.cddb_id)
        else:
            self._musicbrainz_info = None

    def _get_musicbrainz_fallback(self, oppo_value: Optional[str], mb_value: Optional[str]) -> Optional[str]:
        """Get value from MusicBrainz if Oppo value is missing or incomplete."""
        if oppo_value and not oppo_value.endswith("*"):
            return oppo_value
        if self.musicbrainz_info and mb_value:
            return mb_value
        return oppo_value

    @property
    def state(self) -> Optional[MediaPlayerState]:
        """Return the state of the device."""
        if not self.available or not self.device:
            return None
        
        if self.device.power_status == PowerStatus.DISCONNECTED:
            return None
        
        if self.device.power_status in [PowerStatus.OFF, PowerStatus.UNKNOWN]:
            return MediaPlayerState.OFF
        
        if self.playback_status:
            state = self.playback_status
            if state == PlayStatus.OFF:
                return MediaPlayerState.OFF
            if state in [PlayStatus.SETUP, PlayStatus.HOME_MENU, PlayStatus.MEDIA_CENTER]:
                return MediaPlayerState.IDLE
            if state in [PlayStatus.PLAY, PlayStatus.DISC_MENU]:
                return MediaPlayerState.PLAYING
            if state in [PlayStatus.PAUSE, PlayStatus.SLOW_FORWARD, PlayStatus.SLOW_REVERSE, 
                        PlayStatus.FAST_FORWARD, PlayStatus.FAST_REVERSE]:
                return MediaPlayerState.PAUSED
            return MediaPlayerState.STANDBY
        
        return None

    @property
    def device_class(self):
        return MediaPlayerDeviceClass.TV

    @property
    def playback_info(self) -> OppoPlaybackStatus:
        """The current playback info"""
        if not self.device:
            return None
        return self.device.playback_attributes
    
    @property
    def playback_status(self) -> PlayStatus:
        """The current playback status"""
        if not self.device:
            return None        
        return self.device.playback_status

    @property
    def volume_level(self):
        """Volume level of the media player (0..1)."""
        if self.device:
            return float(self.device.volume) / 100.0
        return None

    @property
    def is_volume_muted(self):
        """Boolean if volume is currently muted."""
        if self.device:
            return self.device.is_muted
        return None        

    @property
    def media_content_type(self) -> Optional[str]:
        """Content type of current playing media."""
        if self.device:
            return self.DISC_TYPE_TO_MEDIA_TYPE.get(self.device.disc_type, MediaType.VIDEO)
        return None

    @property
    def media_duration(self) -> Optional[float]:
        """Duration of current playing media in seconds."""
        if not self.playback_info:
            return None
        
        try:
            if self.media_content_type == MediaType.MUSIC:
                return self.playback_info.track_duration.total_seconds()
            if self.media_content_type == MediaType.VIDEO:
                return self.playback_info.total_duration.total_seconds()
        except (AttributeError, TypeError) as err:
            _LOGGER.debug(f"Could not get media duration: {err}")
        
        return None

    @property
    def media_position(self) -> Optional[float]:
        """Position of current playing media in seconds."""
        if not self.playback_info:
            return None
        
        try:
            if self.media_content_type == MediaType.MUSIC:
                return self.playback_info.track_elapsed_time.total_seconds()
            if self.media_content_type == MediaType.VIDEO:
                return self.playback_info.total_elapsed_time.total_seconds()
        except (AttributeError, TypeError) as err:
            _LOGGER.debug(f"Could not get media position: {err}")
        
        return None

    @property
    def media_position_updated_at(self):
        """Last valid time of media position."""
        if self.state in (MediaPlayerState.PLAYING, MediaPlayerState.PAUSED):
            return dt_util.utcnow()
        return None

    @property
    def media_title(self) -> Optional[str]:
        """Title of current playing media."""
        if not self.device:
            return None
        
        if self.media_content_type == MediaType.MUSIC and self.playback_info:
            track_name = self.playback_info.track_name
            # Try to get better name from MusicBrainz if available
            if (not track_name or track_name.endswith("*")) and self.musicbrainz_info:
                if self.musicbrainz_info.track_titles and self.media_track:
                    mb_track_name = self.musicbrainz_info.track_titles.get(self.media_track)
                    if mb_track_name:
                        return mb_track_name
            return track_name
        
        # For video content
        if self.playback_info and self.playback_info.media_file_name:
            return self.playback_info.media_file_name
        
        # Return disc type name as fallback
        return self.DISC_TYPE_NAMES.get(self.device.disc_type)

    @property
    def media_artist(self) -> Optional[str]:
        """Artist of current playing media, music track only."""
        if self.media_content_type == MediaType.MUSIC and self.playback_info:
            mb_artist = self.musicbrainz_info.artist if self.musicbrainz_info else None
            return self._get_musicbrainz_fallback(self.playback_info.track_performer, mb_artist)
        return None

    @property
    def media_album_name(self) -> Optional[str]:
        """Album name of current playing media, music track only."""
        if self.media_content_type == MediaType.MUSIC and self.playback_info:
            mb_title = self.musicbrainz_info.title if self.musicbrainz_info else None
            return self._get_musicbrainz_fallback(self.playback_info.track_album, mb_title)
        return None

    @property
    def media_album_artist(self) -> Optional[str]:
        """Album artist of current playing media, music track only."""
        if self.media_content_type == MediaType.MUSIC and self.playback_info:
            mb_artist = self.musicbrainz_info.artist if self.musicbrainz_info else None
            return self._get_musicbrainz_fallback(self.playback_info.track_performer, mb_artist)
        return None

    @property
    def media_track(self) -> Optional[int]:
        """Track number of current playing media, music track only."""
        if self.media_content_type == MediaType.MUSIC and self.playback_info:
            return self.playback_info.track
        return None

    @property
    def media_image_hash(self) -> Optional[str]:
        if self.media_content_type == MediaType.MUSIC:  
            if self.musicbrainz_info:
                return self.musicbrainz_info.release_id
        return None

    async def async_get_media_image(self):
        if self.media_content_type == MediaType.MUSIC:
            if self.musicbrainz_info and self.musicbrainz_info.image:
                return self.musicbrainz_info.image, "image/jpeg"
        return None

    @property
    def source(self):
        """Name of the current input source."""
        if self.device and self.device.input_source:
            return self.device.input_source.name.replace("_"," ").title()
        return None

    @property
    def source_list(self):
        """List of available input sources."""
        return [e.name.replace("_"," ").title() for e in SetInputSource]

    @property
    def sound_mode(self):
        """Name of the current sound mode."""
        if self.playback_info:
            return self.playback_info.audio_type
        return None

    @property
    def repeat(self) -> Optional[RepeatMode]:
        """Return current repeat mode."""
        if self.playback_info:
            return self.REPEAT_MODE_MAPPING.get(self.playback_info.repeat_mode, RepeatMode.OFF)
        return None

    @property
    def shuffle(self):
        """Boolean if shuffle is enabled."""
        if self.playback_info:
            return self.playback_info.repeat_mode in [OppoRepeatMode.SHUFFLE, OppoRepeatMode.RANDOM]
        return None

    @property
    def supported_features(self):
        return (
            MediaPlayerEntityFeature.PLAY
            | MediaPlayerEntityFeature.PLAY_MEDIA
            | MediaPlayerEntityFeature.PAUSE
            | MediaPlayerEntityFeature.STOP
            | MediaPlayerEntityFeature.VOLUME_SET
            | MediaPlayerEntityFeature.VOLUME_MUTE
            | MediaPlayerEntityFeature.BROWSE_MEDIA
            | MediaPlayerEntityFeature.SEEK
            | MediaPlayerEntityFeature.TURN_OFF
            | MediaPlayerEntityFeature.TURN_ON
            | MediaPlayerEntityFeature.REPEAT_SET
            | MediaPlayerEntityFeature.SHUFFLE_SET
            | MediaPlayerEntityFeature.NEXT_TRACK
            | MediaPlayerEntityFeature.PREVIOUS_TRACK
            | MediaPlayerEntityFeature.SELECT_SOURCE
            | MediaPlayerEntityFeature.VOLUME_STEP
        )

    @property
    def extra_state_attributes(self):
        attrs = {}

        if self.device:
            attrs[ATTR_DEVICE_HDMI_MODE] = str(self.device.hdmi_mode)
            attrs[ATTR_DEVICE_HDR_SETTING] = str(self.device.hdr_setting)
            attrs[ATTR_DEVICE_ZOOM_MODE] = str(self.device.zoom_mode)
            attrs[ATTR_DEVICE_DISC_TYPE] = str(self.device.disc_type)
            attrs[ATTR_DEVICE_CDDB_ID] = self.device.cddb_id
            attrs[ATTR_DEVICE_SUBTITLE_SHIFT] = self.device.subtitle_shift
            attrs[ATTR_DEVICE_OSD_POSITION] = self.device.osd_position

        if self.playback_info:
            attrs[ATTR_PLAYBACK_TRACK_NAME] = self.playback_info.track_name
            attrs[ATTR_PLAYBACK_TRACK_ALBUM] = self.playback_info.track_album
            attrs[ATTR_PLAYBACK_TRACK_PERFORMER] = self.playback_info.track_performer
            attrs[ATTR_PLAYBACK_TRACK] = self.playback_info.track
            attrs[ATTR_PLAYBACK_TRACK_TOTAL] = self.playback_info.track_total
            attrs[ATTR_PLAYBACK_CHAPTER] = self.playback_info.chapter
            attrs[ATTR_PLAYBACK_CHAPTER_TOTAL] = self.playback_info.chapter_total
            attrs[ATTR_PLAYBACK_TRACK_ELAPSED_TIME] = strfdelta(self.playback_info.track_elapsed_time, "%H:%M:%S")
            attrs[ATTR_PLAYBACK_TRACK_REMAINING_TIME] = strfdelta(self.playback_info.track_remaining_time, "%H:%M:%S")
            attrs[ATTR_PLAYBACK_TRACK_DURATION] = strfdelta(self.playback_info.track_duration, "%H:%M:%S")
            attrs[ATTR_PLAYBACK_CHAPTER_ELAPSED_TIME] = strfdelta(self.playback_info.chapter_elapsed_time, "%H:%M:%S")
            attrs[ATTR_PLAYBACK_CHAPTER_REMAINING_TIME] = strfdelta(self.playback_info.chapter_remaining_time, "%H:%M:%S")
            attrs[ATTR_PLAYBACK_CHAPTER_DURATION] = strfdelta(self.playback_info.chapter_duration, "%H:%M:%S")
            attrs[ATTR_PLAYBACK_TOTAL_ELAPSED_TIME] = strfdelta(self.playback_info.total_elapsed_time, "%H:%M:%S")
            attrs[ATTR_PLAYBACK_TOTAL_REMAINING_TIME] = strfdelta(self.playback_info.total_remaining_time, "%H:%M:%S")
            attrs[ATTR_PLAYBACK_TOTAL_DURATION] = strfdelta(self.playback_info.total_duration, "%H:%M:%S")
            attrs[ATTR_PLAYBACK_AUDIO_TYPE] = self.playback_info.audio_type
            attrs[ATTR_PLAYBACK_SUBTITLE_TYPE] = self.playback_info.subtitle_type
            attrs[ATTR_PLAYBACK_ASPECT_RATIO] = self.playback_info.aspect_ratio
            attrs[ATTR_PLAYBACK_REPEAT_MODE] = str(self.playback_info.repeat_mode)
            attrs[ATTR_PLAYBACK_VIDEO_3D_STATUS] = str(self.playback_info.video_3d_status)
            attrs[ATTR_PLAYBACK_VIDEO_HDR_STATUS] = str(self.playback_info.video_hdr_status)
            attrs[ATTR_PLAYBACK_MEDIA_FILE_FORMAT] = self.playback_info.media_file_format
            attrs[ATTR_PLAYBACK_MEDIA_FILE_NAME] = self.playback_info.media_file_name

        return attrs

    async def async_turn_on(self) -> None:
        """Turn the media player on."""
        if not self.device:
            _LOGGER.warning("Cannot turn on: device not available")
            return
        try:
            await self.device.async_send_command(OppoRemoteCode.PON)
        except Exception as err:
            _LOGGER.error(f"Failed to turn on device: {err}")
            raise

    async def async_turn_off(self) -> None:
        """Turn the media player off."""
        if not self.device:
            _LOGGER.warning("Cannot turn off: device not available")
            return
        try:
            await self.device.async_send_command(OppoRemoteCode.POF)
        except Exception as err:
            _LOGGER.error(f"Failed to turn off device: {err}")
            raise

    async def async_mute_volume(self, mute: bool) -> None:
        """Mute the volume."""
        if not self.device:
            _LOGGER.warning("Cannot mute volume: device not available")
            return
        
        try:
            # Only toggle if needed
            if mute != self.is_volume_muted:
                await self.device.async_send_command(OppoRemoteCode.MUT)
        except Exception as err:
            _LOGGER.error(f"Failed to mute volume: {err}")
            raise      

    async def async_set_volume_level(self, volume: float) -> None:
        """Set volume level, range 0..1."""
        if not self.device:
            _LOGGER.warning("Cannot set volume: device not available")
            return
        
        try:
            volume_percent = max(0, min(100, int(volume * 100.0)))
            await self.device.async_set_volume(volume_percent)
        except Exception as err:
            _LOGGER.error(f"Failed to set volume level: {err}")
            raise

    async def async_select_source(self, source: str) -> None:
        """Select input source."""
        if not self.device:
            _LOGGER.warning("Cannot select source: device not available")
            return
        
        try:
            source_key = source.replace(" ", "_").upper()
            source_enum = SetInputSource[source_key]
            await self.device.async_set_input_source(source_enum)
        except KeyError:
            _LOGGER.error(f"Invalid source: {source}")
        except Exception as err:
            _LOGGER.error(f"Failed to select source: {err}")
            raise

    async def async_media_play(self) -> None:
        """Play media."""
        if not self.device:
            return
        try:
            await self.device.async_send_command(OppoRemoteCode.PLA)
        except Exception as err:
            _LOGGER.error(f"Failed to play media: {err}")
            raise

    async def async_media_stop(self) -> None:
        """Stop the media player."""
        if not self.device:
            return
        try:
            await self.device.async_send_command(OppoRemoteCode.STP)
        except Exception as err:
            _LOGGER.error(f"Failed to stop media: {err}")
            raise

    async def async_media_pause(self) -> None:
        """Pause the media player."""
        if not self.device:
            return
        try:
            await self.device.async_send_command(OppoRemoteCode.PAU)
        except Exception as err:
            _LOGGER.error(f"Failed to pause media: {err}")
            raise

    async def async_media_pop_up_menu(self) -> None:
        """Send pop up menu command."""
        if not self.device:
            return
        try:
            await self.device.async_send_command(OppoRemoteCode.MNU)
        except Exception as err:
            _LOGGER.error(f"Failed to open menu: {err}")
            raise

    async def async_media_next_track(self) -> None:
        """Send next track command."""
        if not self.device:
            return
        try:
            await self.device.async_send_command(OppoRemoteCode.NXT)
        except Exception as err:
            _LOGGER.error(f"Failed to skip to next track: {err}")
            raise

    async def async_media_previous_track(self) -> None:
        """Send previous track command."""
        if not self.device:
            return
        try:
            await self.device.async_send_command(OppoRemoteCode.PRE)
        except Exception as err:
            _LOGGER.error(f"Failed to skip to previous track: {err}")
            raise

    async def async_media_seek(self, position: float) -> None:
        """Send seek command."""
        if not self.device:
            return
        
        try:
            # TITLE for music tracks, CHAPTER for video chapters
            seek_type = SetSearchMode.TITLE if self.media_content_type == MediaType.MUSIC else SetSearchMode.CHAPTER
            seek_position = timedelta(seconds=position)
            await self.device.async_set_position(seek_type, seek_position)
        except Exception as err:
            _LOGGER.error(f"Failed to seek to position {position}: {err}")
            raise

    async def async_volume_up(self) -> None:
        """Turn volume up for media player."""
        if not self.device:
            return
        try:
            await self.device.async_send_command(OppoRemoteCode.VUP)
        except Exception as err:
            _LOGGER.error(f"Failed to increase volume: {err}")
            raise

    async def async_volume_down(self) -> None:
        """Turn volume down for media player."""
        if not self.device:
            return
        try:
            await self.device.async_send_command(OppoRemoteCode.VDN)
        except Exception as err:
            _LOGGER.error(f"Failed to decrease volume: {err}")
            raise

    async def async_set_repeat(self, repeat: RepeatMode) -> None:
        """Set repeat mode."""
        if not self.device:
            return
        
        try:
            if repeat == RepeatMode.ONE:
                # Use TRACK for music, CHAPTER for video
                mode = SetRepeatMode.TRACK if self.media_content_type == MediaType.MUSIC else SetRepeatMode.CHAPTER
                await self.device.async_set_repeat_mode(mode)
            elif repeat == RepeatMode.ALL:
                await self.device.async_set_repeat_mode(SetRepeatMode.ALL)
            else:
                await self.device.async_set_repeat_mode(SetRepeatMode.OFF)
        except Exception as err:
            _LOGGER.error(f"Failed to set repeat mode to {repeat}: {err}")
            raise

    async def async_set_shuffle(self, shuffle: bool) -> None:
        """Enable/disable shuffle mode.
        
        Note: Shuffle is only supported for music content.
        """
        if not self.device:
            return
        
        # Shuffle only works for music content
        if self.media_content_type != MediaType.MUSIC:
            _LOGGER.warning("Shuffle is only supported for music content")
            return
        
        try:
            if shuffle:
                await self.device.async_set_repeat_mode(SetRepeatMode.RANDOM)
            else:
                await self.device.async_set_repeat_mode(SetRepeatMode.OFF)
        except Exception as err:
            _LOGGER.error(f"Failed to set shuffle mode: {err}")
            raise
