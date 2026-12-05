"""core/in_app.py: telling an app's own browser from the phone's browser."""

from django.test import SimpleTestCase

from core.in_app import is_in_app_browser

INSTAGRAM_IOS = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Mobile/15E148 Instagram 337.0.3.23.54 (iPhone14,5; iOS 17_5; hr_HR)"
)
FACEBOOK_ANDROID = (
    "Mozilla/5.0 (Linux; Android 14; SM-S911B Build/UP1A.231005.007) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Version/4.0 Chrome/126.0.6478.71 Mobile Safari/537.36 "
    "[FB_IAB/FB4A;FBAV/471.0.0.35.80;]"
)
MESSENGER_IOS = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Mobile/15E148 [FBAN/MessengerForiOS;FBAV/466.0.0.39.109;]"
)
TIKTOK_ANDROID = (
    "Mozilla/5.0 (Linux; Android 13; Pixel 7; wv) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Version/4.0 Chrome/125.0.0.0 Mobile Safari/537.36 trill_350205 BytedanceWebview/d8a21c6"
)
ANDROID_WEBVIEW = (
    "Mozilla/5.0 (Linux; Android 13; SM-A536B; wv) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Version/4.0 Chrome/124.0.6367.179 Mobile Safari/537.36"
)
CHROME_ANDROID = (
    "Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/126.0.0.0 Mobile Safari/537.36"
)
SAFARI_IOS = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1"
)


class InAppBrowserTests(SimpleTestCase):
    def test_the_apps_own_browsers_are_recognised(self):
        """Missed, a person whose photo picker does nothing is never told the way out."""
        for user_agent in (
            INSTAGRAM_IOS,
            FACEBOOK_ANDROID,
            MESSENGER_IOS,
            TIKTOK_ANDROID,
            ANDROID_WEBVIEW,
        ):
            self.assertTrue(is_in_app_browser(user_agent), user_agent)

    def test_the_phones_own_browsers_and_no_header_are_not(self):
        """The line on every page in Chrome or Safari would teach people to ignore it."""
        for user_agent in (CHROME_ANDROID, SAFARI_IOS, ""):
            self.assertFalse(is_in_app_browser(user_agent), user_agent)
