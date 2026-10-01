import json

from prompt_forge.client import Client


def test_the_client_talks_to_an_openai_compatible_endpoint(chat_server):
    base_url = chat_server('{"variations": [{"prompt": "a deer"}]}')
    client = Client(model="stub", base_url=base_url)

    reply = client.complete(
        [{"role": "user", "content": "hi"}],
    )

    assert json.loads(reply) == {"variations": [{"prompt": "a deer"}]}
