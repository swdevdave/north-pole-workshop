# North Pole Workshop

A local holiday chat demo featuring Pip, a fictional elf. The workshop runs in a browser, with a small Python HTTP server and a model served by LM Studio. It sends chat requests to the local model, not a cloud API.

## Run the demo

1. Install Python 3.10+ and open this folder in your terminal.
2. Load a chat model in LM Studio and start its local API on 127.0.0.1:1234. Keep LM Studio bound to localhost.
3. Run: **python -B pip_revision_one.py** (on Windows, **py -B** also works).
4. Open http://127.0.0.1:8768/ and use the one-time code printed in the terminal to visit Pip's Desk.

No Python packages are required. Run **python -B pip_revision_one.py --test** to check one-time pairing, returning sign-in, revocation, and memory with a mock model and temporary data.

## Design

- The home page is browsable before sign-in. The desk uses one-time pairing and a remembered browser.
- Recent conversation and a running recap are session-only. Explicitly selected memories can be kept in local JSON outside the repository. The game reference is separate from editable notes; the local model can still get a fact wrong.
- Fictional wishes scroll in the public storybook ticker. A new recognized wish briefly appears in the signed-in browser without writing to disk.
- The default bind is localhost. Optional trusted-LAN use requires explicit NORTH_POLE_HOST and NORTH_POLE_NETWORK environment variables with a private IPv4 address and its subnet. Keep this HTTP demo off the public internet: it is not an encrypted or production authentication system. Do not submit identifying details or sensitive information.

The fictional examples are not real visitor records. Dandy's World and Roblox are referenced in an unofficial fan context; the reference file lists its sources.

## License

[Personal and household use only](LICENSE). No commercial use, public
hosting, or redistribution beyond the permissions stated in the license.
This is source-available, not open-source software.
