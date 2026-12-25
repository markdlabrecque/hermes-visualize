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

Then start a new chat. To remove: `hermes plugins disable visualize`, then delete the link. Switch both tools off
without removing it in `hermes tools` (toolset `visualize`).

## Where it draws

| Surface | What you get |
| --- | --- |
| Desktop, Webapp | An HTML card (`::preview`), themed by the app. Confirm works. An answered card stays marked "Sent". |
| Conduit (phone) | Native `conduit_show` cards, because a preview page can't send from Conduit. No radar or grid: scores are text. Two questions per card, each card with its own Confirm. Scatter plots and lines over 24 points become tables. |
| Terminal, messaging | Markdown. |

The surface is guessed from the connection, and the agent can set it (`surface`).

## Differences from the Pi Roam version

- One switch for both tools, not one each.
- A card is a file in `$HERMES_HOME/plugin-data/visualize/`; a copy of the chat on another machine needs the host.
- A send is 500 characters at most, so a long set of picks is shortened to numbers, and "Something else" is limited.
- A desktop card is at most 1200 px tall and scrolls beyond that.

## Test

```sh
python3 -m unittest discover -s tests
hermes plugins validate .
```
