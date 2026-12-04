"""reports/links.py: which video and fundraiser links are accepted, and what is stored."""

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, override_settings

from reports import links

REEL = "https://www.instagram.com/reel/DAbc123xyz_/"
YOUTUBE_WATCH = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
YOUTUBE_EMBED = "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ"


class VideoLinkTests(SimpleTestCase):
    def assert_refused(self, address: str) -> None:
        with self.assertRaises(links.LinkError, msg=address):
            links.parse_video(address)

    def test_tracking_codes_are_dropped(self):
        """A share link's tracking codes say who sent it to whom, so they are never stored."""
        cases = {
            REEL + "?igsh=MWx0ZGk&utm_source=ig_web": REEL,
            "https://youtu.be/dQw4w9WgXcQ?si=AbCdEf": YOUTUBE_WATCH,
            YOUTUBE_WATCH + "&t=10s&si=AbCdEf&feature=shared": YOUTUBE_WATCH,
            "https://www.tiktok.com/@macka.zg/video/7301234567890123456?is_from_webapp=1": (
                "https://www.tiktok.com/@macka.zg/video/7301234567890123456"
            ),
        }
        for pasted, stored in cases.items():
            with self.subTest(pasted=pasted):
                self.assertEqual(links.parse_video(pasted).url, stored)

    def test_every_form_of_an_instagram_reel_is_stored_the_same_way(self):
        """The embed address was checked by hand for one form only, so all forms become it."""
        forms = [
            "https://instagram.com/reel/DAbc123xyz_",
            "https://m.instagram.com/reels/DAbc123xyz_/",
            "https://www.instagram.com/neka.udruga/reel/DAbc123xyz_/",
            "HTTPS://WWW.INSTAGRAM.COM/reel/DAbc123xyz_/",
            "https://www.instagram.com./reel/DAbc123xyz_/",
        ]
        for pasted in forms:
            with self.subTest(pasted=pasted):
                video = links.parse_video(pasted)
                self.assertEqual((video.url, video.embed_url), (REEL, REEL + "embed/"))

    def test_an_instagram_profile_is_not_a_video(self):
        """Only a reel, post or IGTV address names one video; a profile page would embed nothing."""
        self.assert_refused("https://www.instagram.com/neka.udruga/")

    def test_reels_are_upright_and_posts_are_not(self):
        """The page reserves a tall frame for upright videos; a wrong shape crops the player."""
        self.assertTrue(links.parse_video(REEL).portrait)
        self.assertFalse(links.parse_video("https://www.instagram.com/p/DAbc123xyz_/").portrait)

    def test_tiktok_short_link_is_refused(self):
        """A vm.tiktok.com short link is refused because only TikTok knows where it leads."""
        self.assert_refused("https://vm.tiktok.com/ZMabc123/")

    def test_tiktok_uses_the_documented_player(self):
        """TikTok documents only the player/v1 address; embed/v2 is undocumented."""
        video = links.parse_video("https://www.tiktok.com/@macka.zg/video/7301234567890123456")
        self.assertEqual(video.embed_url, "https://www.tiktok.com/player/v1/7301234567890123456")
        self.assertTrue(video.portrait)

    def test_youtube_plays_from_the_no_cookie_domain(self):
        """YouTube's privacy-enhanced player sets no cookies until the visitor plays."""
        for pasted in (
            YOUTUBE_WATCH,
            "https://youtu.be/dQw4w9WgXcQ",
            "https://m.youtube.com/watch/?v=dQw4w9WgXcQ",
        ):
            with self.subTest(pasted=pasted):
                video = links.parse_video(pasted)
                self.assertEqual((video.url, video.embed_url), (YOUTUBE_WATCH, YOUTUBE_EMBED))

    def test_youtube_short_keeps_its_address_and_is_upright(self):
        """A short is an upright video, so it keeps the shorts address and the tall frame."""
        video = links.parse_video("https://www.youtube.com/shorts/dQw4w9WgXcQ?feature=share")
        self.assertEqual(video.url, "https://www.youtube.com/shorts/dQw4w9WgXcQ")
        self.assertEqual(video.embed_url, YOUTUBE_EMBED)
        self.assertTrue(video.portrait)

    def test_youtube_id_must_have_the_known_shape(self):
        """The id is pasted into the embed address, so free text must never pass as an id."""
        self.assert_refused("https://www.youtube.com/watch?v=short")
        self.assert_refused("https://www.youtube.com/watch?v=dQw4w9WgXcQ/../../x")
        self.assert_refused("https://www.youtube.com/watch")
        self.assert_refused("https://www.youtube.com/embed/dQw4w9WgXcQ")

    def test_facebook_video_gets_the_plugin_player(self):
        """Facebook's player takes the video's address as one encoded parameter."""
        cases = {
            "https://m.facebook.com/watch/?v=1234567890&ref=sharing": (
                "https://www.facebook.com/watch/?v=1234567890",
                "https://www.facebook.com/plugins/video.php"
                "?href=https%3A%2F%2Fwww.facebook.com%2Fwatch%2F%3Fv%3D1234567890&show_text=false",
            ),
            "https://www.facebook.com/udruga.sapa/videos/1234567890": (
                "https://www.facebook.com/udruga.sapa/videos/1234567890/",
                "https://www.facebook.com/plugins/video.php"
                "?href=https%3A%2F%2Fwww.facebook.com%2Fudruga.sapa%2Fvideos%2F1234567890%2F"
                "&show_text=false",
            ),
        }
        for pasted, expected in cases.items():
            with self.subTest(pasted=pasted):
                video = links.parse_video(pasted)
                self.assertEqual((video.url, video.embed_url), expected)

    def test_facebook_links_that_need_resolving_are_plain_links(self):
        """Reels, /share/ and fb.watch links get no player: resolving them would mean fetching."""
        cases = {
            "https://www.facebook.com/reel/1234567890": "https://www.facebook.com/reel/1234567890/",
            "https://www.facebook.com/share/v/1AbCdEfGh/?mibextid=x": (
                "https://www.facebook.com/share/v/1AbCdEfGh/"
            ),
            "https://fb.watch/abcDEF123/": "https://fb.watch/abcDEF123/",
        }
        for pasted, stored in cases.items():
            with self.subTest(pasted=pasted):
                video = links.parse_video(pasted)
                self.assertEqual((video.url, video.embed_url), (stored, ""))

    def test_facebook_page_name_of_dots_is_refused(self):
        """ "/../videos/1/" is not a page: it would climb out of the path inside the player."""
        self.assert_refused("https://www.facebook.com/../videos/1234567890/")

    def test_only_https_is_accepted(self):
        """The address becomes a link and a frame on the page: never http or a script."""
        self.assert_refused("http://www.instagram.com/reel/DAbc123xyz_/")
        self.assert_refused("javascript:alert(1)")
        self.assert_refused("www.instagram.com/reel/DAbc123xyz_/")

    def test_hosts_that_only_look_like_an_accepted_site_are_refused(self):
        """A scam page on a look-alike host must not appear as a video from Instagram."""
        self.assert_refused("https://www.instagram.com.evil.example/reel/DAbc123xyz_/")
        self.assert_refused("https://evilinstagram.com/reel/DAbc123xyz_/")
        self.assert_refused("https://vimeo.com/123456789")

    def test_user_info_in_the_address_is_refused(self):
        """In "https://www.instagram.com@evil.example/" the real host is evil.example."""
        self.assert_refused("https://www.instagram.com@evil.example/reel/DAbc123xyz_/")
        self.assert_refused("https://user:pass@www.instagram.com/reel/DAbc123xyz_/")

    def test_unusual_port_is_refused(self):
        """Another port is another service on the same host name."""
        self.assert_refused("https://www.instagram.com:8443/reel/DAbc123xyz_/")
        self.assertEqual(
            links.parse_video("https://www.instagram.com:443/reel/DAbc123xyz_/").url, REEL
        )

    def test_non_ascii_digits_are_refused(self):
        """Fullwidth or Arabic-Indic digits would end up in the embed address."""
        self.assert_refused("https://www.tiktok.com/@macka.zg/video/７３０１２３４５６７")
        self.assert_refused("https://www.facebook.com/reel/١٢٣٤٥٦٧٨٩٠")

    def test_pasted_whitespace_around_is_dropped_inside_is_refused(self):
        """People paste with a trailing space or newline; a space inside is a broken paste."""
        self.assertEqual(links.parse_video(" https://youtu.be/dQw4w9WgXcQ\n").url, YOUTUBE_WATCH)
        self.assert_refused("https://youtu.be/dQw4w 9WgXcQ")

    def test_overlong_address_is_refused(self):
        """The database column holds MAX_LENGTH characters."""
        padding = "a" * links.MAX_LENGTH
        self.assert_refused(f"{YOUTUBE_WATCH}&x={padding}")

    def test_sandbox_only_for_the_players_seen_working_with_it(self):
        """An untested sandbox may break a player, so TikTok (never seen playing) gets none."""
        sandboxed = {
            REEL: links.PLAYER_SANDBOX,
            YOUTUBE_WATCH: links.PLAYER_SANDBOX,
            "https://www.facebook.com/watch/?v=1234567890": links.PLAYER_SANDBOX,
            "https://www.tiktok.com/@macka.zg/video/7301234567890123456": "",
        }
        for pasted, sandbox in sandboxed.items():
            with self.subTest(pasted=pasted):
                self.assertEqual(links.parse_video(pasted).sandbox, sandbox)

    def test_sandbox_never_lets_a_player_move_the_page(self):
        """With allow-top-navigation a player could send the visitor away from the report."""
        self.assertNotIn("allow-top-navigation", links.PLAYER_SANDBOX)

    def test_the_note_says_whether_a_player_loads(self):
        """A visitor is told before pressing whether content loads here or a link opens."""
        with_player = links.parse_video(YOUTUBE_WATCH)
        plain_link = links.parse_video("https://fb.watch/abcDEF123/")
        self.assertEqual(with_player.note, str(links.EMBED_NOTE[links.YOUTUBE]))
        self.assertEqual(plain_link.note, str(links.LINK_NOTE[links.FACEBOOK]))

    def test_form_cleaning_returns_the_stored_form_or_a_form_error(self):
        """The field is optional: empty stays empty, anything else is stored canonical."""
        self.assertEqual(links.clean_video("   "), "")
        self.assertEqual(links.clean_video(REEL + "?igsh=x"), REEL)
        with self.assertRaises(ValidationError) as caught:
            links.clean_video("https://vimeo.com/123456789")
        self.assertEqual(caught.exception.code, "video_link")

    def test_a_stored_link_the_rules_no_longer_accept_is_not_shown(self):
        """Rules may tighten after a link was stored; the page then shows no video, no error."""
        self.assertIsNone(links.video_or_none("https://vm.tiktok.com/ZMabc123/"))
        self.assertIsNone(links.video_or_none(""))
        self.assertEqual(links.video_or_none(REEL).url, REEL)


@override_settings(FUNDRAISER_HOSTS=["4fund.com", "gofundme.com"])
class FundraiserLinkTests(SimpleTestCase):
    def assert_refused(self, address: str) -> None:
        with self.assertRaises(links.LinkError, msg=address):
            links.parse_fundraiser(address)

    def test_tracking_codes_are_dropped(self):
        """As for videos: the stored address names the fundraiser and nothing else."""
        link = links.parse_fundraiser("https://www.gofundme.com/f/pomoc-za-mrvicu?utm_source=fb")
        self.assertEqual(link.url, "https://www.gofundme.com/f/pomoc-za-mrvicu")
        self.assertEqual(link.host, "gofundme.com")

    def test_hosts_off_the_list_are_refused(self):
        """Money links are the riskiest thing on a report: only the listed sites, exactly."""
        self.assert_refused("https://paypal.me/netko")
        self.assert_refused("https://gofundme.com.evil.example/f/pomoc")
        self.assert_refused("https://m.gofundme.com/f/pomoc")

    def test_only_a_fundraiser_page_of_a_listed_site_is_accepted(self):
        """The site's front page or search is not somebody's fundraiser."""
        self.assert_refused("https://www.gofundme.com/")
        self.assert_refused("https://www.gofundme.com/s?q=macka")
        self.assert_refused("https://4fund.com/hr/")
        for accepted in (
            "https://4fund.com/hr/abc123",
            "https://4fund.com/abc123/s/pomoc-za-mrvicu",
            "https://4fund.com/profile/udruga-sapa",
        ):
            with self.subTest(accepted=accepted):
                self.assertEqual(links.parse_fundraiser(accepted).url, accepted)

    @override_settings(FUNDRAISER_HOSTS=["https://www.4fund.com/", " GoFundMe.com "])
    def test_hosts_setting_may_be_written_as_addresses(self):
        """An operator who pastes "https://www.4fund.com/" into the setting means 4fund.com."""
        self.assertEqual(links.fundraiser_hosts(), ["4fund.com", "gofundme.com"])
        self.assertEqual(links.parse_fundraiser("https://4fund.com/hr/abc123").host, "4fund.com")

    @override_settings(FUNDRAISER_HOSTS=["example.org"])
    def test_a_host_added_by_setting_gets_the_generic_path_rule(self):
        """A new host has no known path shape yet: plain path segments, no query."""
        link = links.parse_fundraiser("https://www.example.org/akcija/mrvica?ref=x")
        self.assertEqual(link.url, "https://www.example.org/akcija/mrvica")
        self.assert_refused("https://example.org/")
        self.assert_refused("https://example.org/akcija/<script>")

    def test_the_form_error_names_the_accepted_sites(self):
        """A refused poster must learn which sites are accepted, not only that this one is not."""
        self.assertEqual(links.clean_fundraiser(""), "")
        with self.assertRaises(ValidationError) as caught:
            links.clean_fundraiser("https://paypal.me/netko")
        self.assertEqual(caught.exception.code, "fundraiser_link")
        self.assertIn("4fund.com", caught.exception.params["hosts"])
        self.assertIn("gofundme.com", caught.exception.params["hosts"])

    def test_a_stored_link_stops_showing_when_its_host_leaves_the_list(self):
        """Removing a host from the setting must take its links off every page at once."""
        stored = "https://www.gofundme.com/f/pomoc-za-mrvicu"
        self.assertEqual(links.fundraiser_or_none(stored).url, stored)
        with override_settings(FUNDRAISER_HOSTS=["4fund.com"]):
            self.assertIsNone(links.fundraiser_or_none(stored))
