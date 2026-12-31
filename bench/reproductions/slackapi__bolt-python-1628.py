from slack_bolt.request.request import BoltRequest


class TestRequestFormBody:
    def test_form_body_containing_the_word_payload(self):
        req = BoltRequest(
            body="command=%2Fdeploy&text=show+payload+size&team_id=T111&user_id=W111&trigger_id=111.111.xxx",
            headers={"content-type": ["application/x-www-form-urlencoded"]},
        )
        assert req.body == {
            "command": "/deploy",
            "text": "show payload size",
            "team_id": "T111",
            "user_id": "W111",
            "trigger_id": "111.111.xxx",
        }
