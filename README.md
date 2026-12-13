# North Pole Workshop

North Pole Workshop is a local AI Christmas experience. Browse the Toy Shelf
and Elf Gazette, then ring the bell at Pip's Desk to talk about your wish list.
Pip is a fictional elf powered by a model running on your own computer.

## Screenshots

**Workshop entrance.** The Christmas countdown uses the visitor's local time,
and the Wish Wire cycles through 30 fictional entries.

![Workshop entrance with a Christmas countdown, scrolling Wish Wire, and Connect with an Elf button](docs/workshop-home.png)

**Pip's Desk.** A staged telescope conversation shows short reply bubbles and
the one-time wish highlight. No real visitor data is used in these images.

![Pip's Desk showing a fictional telescope wish and two reply bubbles](docs/pips-desk.png)

## Run it locally

1. Install Python 3.10+ and open this folder in a terminal.
2. Load a chat model in LM Studio and start its local API at
   127.0.0.1:1234. Keep the model API bound to localhost.
3. Start the workshop:

       python -B pip_revision_one.py

   On Windows, you can also use **py -B pip_revision_one.py**.
4. Visit <http://127.0.0.1:8768/>. The home page is open to browse. Use the
   one-time code in the terminal when you open Pip's Desk. The same browser
   can return without a fresh code for up to 30 days, unless you select
   **Forget this tablet** or clear the browser's site data.

## Personalize the Wish Wire (optional)

A grown-up can start the demo with a first name or, preferably, a nickname:

    python -B pip_revision_one.py --wish-name "Snowdrop"

On Windows, **py -B** works too. Send a wish such as "I want a telescope."
The temporary entry will say **Snowdrop: a telescope** in the paired browser
only. Without the option, it says **Your wish**. The demo never asks the
child for a name, writes the nickname into wish memory, or puts it on the
shared fictional ticker. Don't commit a real name or launch command into Git.

## How it works

| Layer | What it does |
| --- | --- |
| HTML, CSS, and JavaScript | Renders the workshop, countdown, animated inline typing lights, and wish highlights. Joining the desk doesn't wipe or automatically send an unfinished draft. |
| Python HTTP server | Serves the site, checks the pairing code, and builds each model request from the current question, recent turns, and relevant notes. |
| LM Studio | Runs the chat model locally. No cloud API is required. |
| Local JSON | Stores approved highlights in a local JSON file outside the repo and loads them back in later chats. |

**Memory works in two layers.** Pip keeps a running recap for the current
chat; that recap is not written to disk. To carry a wish or other highlight
into a later chat, choose **Review this chat's wishes** and save selected
items. You can also say **Remember this wish: a telescope**. These saved
notes persist in local JSON across browser and server restarts. The file holds
up to 500 approved highlights; it does not store every question. Pip gets
up to five relevant saved notes on later replies, not a transcript of your
old chats. Matching notes come first; explicit favorites and priorities break
ties. A broad recall question gets a short selection, and unrelated
questions do not receive saved notes.

Recognized wishes can briefly appear in the signed-in browser without
being added to the fictional public ticker. This does not save them.

To inspect saved notes, run **python -B pip_revision_one.py --show**.
To delete those notes, run **python -B pip_revision_one.py --clear**.

## Verify the demo

    python -B pip_revision_one.py --test

The self-test uses a mock model and temporary data. It checks one-time-code
reuse, sign-in persistence across restart, revocation, and loading saved notes after restart, and clearing notes. No Python packages are required.

## Network and privacy

The app binds to localhost by default. Bringing it onto a trusted home LAN
requires explicit **NORTH_POLE_HOST** and **NORTH_POLE_NETWORK** settings with
a private IPv4 address and its subnet. This is an HTTP demo, not a production
authentication setup. Keep it off the public internet and keep sensitive
information out of the chat.

## License

[Personal and household use only](LICENSE). No commercial use, public
hosting, or redistribution beyond the permissions stated in the license.
This is source-available, not open-source software.
