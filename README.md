# Visualize for Hermes

Draws complex answers inline. The agent sends data only; the plugin draws it. A port of the Pi Roam plugin
`mark.visualize`.

- `visualize_explain`: a finding. The answer in one sentence, then figures, each with the sentence it shows: large
  numbers, bar, line and scatter charts, tables. Caveats fold away.
- `visualize_choose`: a choice. 1 to 8 questions, a grid for two criteria or a radar chart per option for three or
  more, "Pros and cons", "Something else", and one Confirm button that sends all the picks as one message.

While it is enabled, desktop chats are told to ask trade-off decisions with `visualize_choose`. Plain yes/no
questions stay with Hermes' `clarify`.

## Install

```sh
ln -s ~/Projects/hermes-visualize ~/.hermes/plugins/visualize
hermes plugins enable visualize
```

The tools and hooks load on enable; the desktop half's backend route (`/api/plugins/visualize/`) needs a gateway
restart. In the app, switch **Visualize** on under Capabilities → Plugins (desktop halves start off). Then start a new
chat.

A Desktop app on another machine loads desktop halves from that machine's `~/.hermes/desktop-plugins/`: copy
`desktop/plugin.js` to `~/.hermes/desktop-plugins/visualize/plugin.js` there.

To remove: `hermes plugins disable visualize`, then delete the link. Switch both tools off without removing it in
`hermes tools` (toolset `visualize`).

## Where it draws

| Surface | What you get |
| --- | --- |
| Desktop and Webapp, desktop half on | Native card (`::visualize`), sent answers stay marked. |
| Desktop and Webapp, desktop half off or absent | HTML card (`::preview`). Confirm works, 500 characters a send. |
| Conduit (phone) | Native `conduit_show` cards. No radar or grid. Each question is one card: a heading, a small bar chart per option side by side (two columns when there are four), and radio-style buttons that start on the recommended option (else the first). The pick shows as a green "✓ Selected" above its chart; the other options carry a small dot, because Conduit cards can't hide an element and a blank label falls back to its own text. Two questions per card, each card with its own Confirm. Scatter plots and lines over 24 points become tables. |
| Terminal, messaging | Markdown. |

The surface is guessed from the connection, and the agent can set it (`surface`). "Desktop half on" means one pinged
this host in the last 20 minutes, so with two apps open where only one has it, the other shows the `::visualize` line.
A chat made on desktop and opened on the phone has no phone card for that line.

## Differences from the Pi Roam version

- One switch for both tools, not one each.
- A card is a file in `$HERMES_HOME/plugin-data/visualize/`; a copy of the chat on another machine needs the host.
- The `::preview` fallback sends at most 500 characters, so a long set of picks is shortened, and is at most 1200 px tall.

## Test

```sh
python3 -m unittest discover -s tests
hermes plugins validate .
```
