"""Whether a page is open inside an app's own browser (Instagram, Facebook,
Messenger, TikTok, an Android WebView such as Viber's).

The one place the site names browsers: an in-app browser offers no feature
a page can test, and no documented way out of it, but picking a photo and
downloading may not work there. Pages with a file field or a download then
say how to open the page in the phone's browser (docs/ARCHITECTURE.md,
"Sharing"): an owner's page through the emailed link, because its own
address needs the owner's cookie. The tokens are the ones the apps send in their User-Agent:
"Instagram"; "FBAN", "FBAV" and "FB_IAB" for Facebook and Messenger;
"musical_ly", "trill_" and "BytedanceWebview" for TikTok; and Android's
WebView marker "; wv)". Not seen in a real app; the owner's phone checklist
covers it (docs/NEEDS_OWNER.md).
"""

import re

IN_APP_USER_AGENT = re.compile(
    r"Instagram|FBAN/|FBAV/|FB_IAB|musical_ly|trill_|BytedanceWebview|; wv\)"
)


def is_in_app_browser(user_agent: str) -> bool:
    return bool(IN_APP_USER_AGENT.search(user_agent))
