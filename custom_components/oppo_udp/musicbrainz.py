"""Musicbrainz Query Helper"""

import logging
from dataclasses import dataclass, field
from typing import Dict, Optional

import musicbrainzngs

from .async_helpers import async_wrap

_LOGGER = logging.getLogger(__name__)

@dataclass
class MusicBrainzInfo:
    """MusicBrainz disc information."""
    disc_id: str
    release_id: Optional[str] = None
    artist: Optional[str] = None
    title: Optional[str] = None
    track_titles: Optional[Dict[int, str]] = field(default=None)
    image: Optional[bytes] = None

def musicbrainz_get_info(disc_id: str) -> MusicBrainzInfo:
    """Get disc information from MusicBrainz."""
    if not disc_id:
        _LOGGER.debug("Empty disc_id provided")
        return MusicBrainzInfo(disc_id="")
    
    try:
        # The "recordings" and "artists" includes provide detailed track info
        response = musicbrainzngs.get_releases_by_discid(
            disc_id, includes=["recordings", "artists"]
        )
        return _parse_response(disc_id, response)
    except musicbrainzngs.ResponseError as err:
        _LOGGER.info(f"MusicBrainz API error for disc {disc_id}: {err}")
        return MusicBrainzInfo(disc_id)
    except Exception as err:
        _LOGGER.warning(f"Could not get disc information for {disc_id}: {err}")
        return MusicBrainzInfo(disc_id)

def _parse_response(disc_id: str, response: dict) -> MusicBrainzInfo:
    """Parse MusicBrainz response."""
    if response.get('disc'):
        release_list = response['disc'].get('release-list', [])
        if release_list:
            # Use the first release for this disc
            rel = release_list[0]
            return _info_from_release(disc_id, rel)
        _LOGGER.debug(f"No releases found for disc {disc_id}")
        return MusicBrainzInfo(disc_id)
    
    if response.get("cdstub"):
        _LOGGER.debug(f"CDSTUB found for disc {disc_id}")
        cdstub = response["cdstub"]
        return MusicBrainzInfo(
            disc_id=disc_id,
            artist=cdstub.get("artist"),
            title=cdstub.get("title"),
        )
    
    _LOGGER.debug(f"No disc information found for {disc_id}")
    return MusicBrainzInfo(disc_id)

def _info_from_release(disc_id: str, rel: dict) -> MusicBrainzInfo:
    """Extract information from a MusicBrainz release."""
    mbid = rel.get("id")
    title = rel.get("title")
    artist = None
    tracks: Dict[int, str] = {}

    _LOGGER.debug(f"Processing release {mbid}: {title}")

    # Extract artist name
    artist_credit = rel.get("artist-credit")
    if artist_credit and len(artist_credit) > 0:
        artist = artist_credit[0].get("artist", {}).get("name")

    # Find the matching disc and extract track information
    for medium in rel.get("medium-list", []):
        for disc in medium.get("disc-list", []):
            if disc.get("id") == disc_id:
                # Extract track titles
                for track in medium.get("track-list", []):
                    try:
                        position = int(track.get("position", 0))
                        recording_title = track.get("recording", {}).get("title")
                        if position and recording_title:
                            tracks[position] = recording_title
                    except (ValueError, KeyError) as err:
                        _LOGGER.debug(f"Error parsing track: {err}")
                        continue
                
                _LOGGER.debug(f"Found {len(tracks)} tracks for disc {disc_id}")
                
                # Try to get cover art
                image = _get_image(mbid) if mbid else None
                if image:
                    _LOGGER.debug(f"Retrieved cover art for {mbid}")
                
                return MusicBrainzInfo(disc_id, mbid, artist, title, tracks, image)

    _LOGGER.debug(f"Disc {disc_id} not found in medium list")
    return MusicBrainzInfo(disc_id, mbid, artist, title, None, None)

def _get_image(release_id: str) -> Optional[bytes]:
    """Get cover art image for a release."""
    if not release_id:
        return None
    
    try:
        return musicbrainzngs.get_image_front(release_id, size="500")
    except musicbrainzngs.ResponseError as err:
        _LOGGER.debug(f"No cover art available for release {release_id}: {err}")
    except Exception as err:
        _LOGGER.warning(f"Error retrieving cover art for {release_id}: {err}")
    
    return None


# Create async version of the function
async_musicbrainz_get_info = async_wrap(musicbrainz_get_info)
