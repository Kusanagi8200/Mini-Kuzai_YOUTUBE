"""Read-only live YouTube evidence. No upload or credential-file writes."""
import argparse
import os
import re
import stat
from pathlib import Path

TARGET_CHANNEL = "UC9MDfq5s-6j_twe4xJH_XXA"
TOKEN = Path("/root/.config/mini-kuzai-youtube/token.json")
READ_SCOPE = "https://www.googleapis.com/auth/youtube.readonly"
URL = "https://youtube.googleapis.com/youtube/v3/videos"

def verified(data, video_id):
    if type(video_id) is not str or re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id) is None:
        return False
    try:
        items = data["items"]
        if type(items) is not list or len(items) != 1:
            return False
        item = items[0]
        return (item["id"] == video_id
                and item["snippet"]["channelId"] == TARGET_CHANNEL
                and item["status"]["privacyStatus"] == "public"
                and item["status"]["uploadStatus"] == "processed")
    except (KeyError, TypeError, IndexError):
        return False

def observe(session, video_id):
    if type(video_id) is not str or re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id) is None:
        return False
    # Fixed endpoint and GET only. Never return response contents.
    response = session.get(URL, params={"part":"snippet,status","id":video_id},
                           timeout=15, allow_redirects=False)
    return response.status_code == 200 and verified(response.json(), video_id)

def live(video_id):
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import AuthorizedSession
    st = TOKEN.lstat()
    if (os.geteuid() != 0 or not stat.S_ISREG(st.st_mode)
            or st.st_uid != 0 or stat.S_IMODE(st.st_mode) != 0o600):
        return False
    # AuthorizedSession may refresh in memory, never save credentials to disk.
    credentials = Credentials.from_authorized_user_file(str(TOKEN), scopes=[READ_SCOPE])
    with AuthorizedSession(credentials) as session:
        return observe(session, video_id)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video-id", required=True)
    args = parser.parse_args()
    try:
        passed = live(args.video_id) is True
    except Exception:
        passed = False
    print("##### SECTION RESULTS FOR ASSISTANT ######")
    print("YOUTUBE_LIVE_PUBLIC=" + str(int(passed)))
    print("PUBLICATION_PERFORMED=0")
    return 0 if passed else 1

if __name__ == "__main__":
    raise SystemExit(main())
