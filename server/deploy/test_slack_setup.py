"""Check that shared-bot setup accepts only the existing posting-only identity."""
import unittest
from enable_slack import validate_identity, TEAM, BOT, BOT_USER


class SlackIdentityTests(unittest.TestCase):
    def test_expected_posting_only_bot_is_accepted(self):
        validate_identity({"team_id": TEAM, "bot_id": BOT, "user_id": BOT_USER}, {"chat:write", "incoming-webhook"})

    def test_other_identity_or_broader_permissions_are_rejected(self):
        good = {"team_id": TEAM, "bot_id": BOT, "user_id": BOT_USER}
        for key in good:
            changed = {**good, key: "different"}
            with self.assertRaises(ValueError):
                validate_identity(changed, {"chat:write"})
        for scopes in (set(), {"incoming-webhook"}, {"chat:write", "channels:history"}):
            with self.assertRaises(ValueError):
                validate_identity(good, scopes)


if __name__ == "__main__":
    unittest.main()
