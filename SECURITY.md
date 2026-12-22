# Security

## Reporting a vulnerability

Please do not put the details in a public issue. Use **Report a vulnerability** on the
repository's [Security tab](https://github.com/smidjaworks/smidja-studio/security), which only the
maintainers can read. If the button is not there, open an issue that says only that you have
something to report, and we will arrange a private way to send it.

Say which version you run (settings › about), what happens, and how to make it happen. Leave out
API keys and anything private from your game.

This is a hobby project, so there is no promised response time and no bounty. Fixes go into the
latest release only; older versions are not patched.

## Your data stays with you

Smidja Studio runs on your computer. There is no account, no telemetry, no analytics and no crash
reporting, and we run no server that your work could be sent to. We do not receive, collect or
store your games, prompts, pictures, settings or keys.

- **Your work** is ordinary files in your game's folder and in the app's own folder
  (`~/.asset-workbench`), including the logs. They are not encrypted: whoever can read your files
  can read them.
- **API keys** you enter in the app are kept in your operating system's credential store (Windows
  Credential Manager, macOS Keychain, the Secret Service on Linux), never in the settings file.

## What does connect to the internet

**The update check** is the one connection the app makes on its own account. Once a day, unless
you change it, it asks GitHub for the latest release. The request holds nothing about you or your
games, though GitHub sees your IP address, as any site does. When you choose to install an update,
the setup is downloaded from GitHub too. Set settings › updates to *never* to turn the check off.

**Services you connect** are everything else. They are other people's software and services, you
choose them, and the app talks to them directly, with nothing of ours in between:

| Service                                    | What it is sent                                                                 |
| ------------------------------------------ | ------------------------------------------------------------------------------- |
| ComfyUI, on your computer or hosted        | the workflow, your prompts, and the pictures and other files a render uses      |
| an LLM, local or a provider such as OpenAI | your prompts and chats, and what they draw on: board and catalog text, pictures |
| web search (off until you turn it on)      | the search words and the addresses of pages to read                             |
| an AI agent you connect over MCP           | whatever it reads with the app's tools, which it may pass on to its own model   |

A hosted service also gets the key you saved for it. The app checks that the
services you saved still answer, when it starts and from time to time after, with a tiny request
that holds none of your work. What a service does with what it
receives, how long it keeps it and whether it trains on it is up to that service: read its terms
and privacy policy, and do not send it what you may not share.

To keep all your work on your own computer, use a local ComfyUI and a local LLM (ollama, LM Studio,
vLLM), leave web search off, and connect no agent that uses a hosted model.

Software the app runs on or beside has its own connections, which we do not control: Microsoft's
WebView2, which draws the window on Windows, ComfyUI's custom nodes, or `uv` and `npx` downloading
packages when you run from source.

## How the app is protected, and what it does not protect against

- The server listens on `127.0.0.1` only, so other computers cannot reach it. It refuses requests
  under any other host name, and changes sent by other websites.
- It has no login. Any program already running on your computer can use it, as it could your files.
  Do not put it behind a proxy or a tunnel, or otherwise open it to a network.
- An update's setup is checked against the SHA-256 checksum published with the release before it is
  run. That catches a damaged download; it is not a signature.
- ComfyUI is a separate program. Its custom nodes are code that runs with your permissions: install
  only those you trust, and take the same care with workflows and models from strangers.
