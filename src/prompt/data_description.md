Data Description for Spotify Playlist Tracks Dataset
* track_id (string) – Unique Spotify ID for the track.
* track_name (string) – Title of the track.
* track_artist (string) – Name of the primary artist of the track.
* track_popularity (integer, 0–100) – Popularity score assigned by Spotify (lower means more popular, for example 1 is more popular than 2).
* track_album_id (string) – Unique Spotify ID for the album the track belongs to.
* track_album_name (string) – Name of the album.
* track_album_release_date (string / date) – Release date of the album (format: YYYY-MM-DD).
* playlist_name (string) – Name of the playlist the track was part of.
* playlist_id (string) – Unique Spotify ID for the playlist.
* playlist_genre (string) – General genre of the playlist (e.g., pop, rock, rap).
* playlist_subgenre (string) – Subgenre of the playlist (e.g., dance pop, modern rock).

Audio Features (from Spotify’s API)
* danceability (float, 0.0–1.0) – How suitable a track is for dancing, based on tempo, rhythm stability, beat strength, etc.
* energy (float, 0.0–1.0) – Perceptual measure of intensity and activity (higher = more energetic).
* key (integer, 0–11) – Musical key of the track (C=0, C♯/D♭=1, …, B=11).
* loudness (float, in dB) – Overall loudness of the track (negative values; closer to 0 = louder).
* mode (integer, 0 or 1) – Modality of the track (0 = minor, 1 = major).
* speechiness (float, 0.0–1.0) – Presence of spoken words (higher values = more speech-like).
* acousticness (float, 0.0–1.0) – Confidence measure of whether the track is acoustic.
* instrumentalness (float, 0.0–1.0) – Likelihood the track has no vocals (values closer to 1 = instrumental).
* liveness (float, 0.0–1.0) – Probability the track was performed live.
* valence (float, 0.0–1.0) – Musical positiveness (higher = happier/cheerful, lower = sad/angry).
* tempo (float, BPM) – Estimated beats per minute.
* duration_ms (integer, milliseconds) – Length of the track.

NOTE:
* artist is equivalent to singer
* track is equlivalent to song
