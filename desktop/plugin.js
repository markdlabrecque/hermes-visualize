// Visualize, desktop half: `::visualize{id="…"}` drawn natively in the transcript. The card's data comes from this
// plugin's backend; all of it is rendered as text.
import { Button, cn, host, Input, TRANSCRIPT_DIRECTIVE_AREA } from '@hermes/plugin-sdk'
import { useEffect, useState } from 'react'
import { jsx, jsxs } from 'react/jsx-runtime'

const CARD_ID = /^[0-9a-f]{12}$/
const SEEN_EVERY_MS = 10 * 60 * 1000
const COLORS = ['var(--ui-accent)', '#d9822b', '#8b6fd6', '#2f9e77']
const muted = 'text-(--ui-text-tertiary)'
const rule = 'var(--ui-stroke-secondary, var(--ui-stroke-tertiary))'

let rest = null

const el = (tag, props, ...children) =>
  children.length > 1 ? jsxs(tag, { ...props, children }) : jsx(tag, { ...props, children: children[0] })
const div = (className, ...children) => el('div', { className }, ...children)
const color = index => COLORS[index % COLORS.length]
const num = (value, unit) => {
  const text = new Intl.NumberFormat('en', { maximumFractionDigits: 4 }).format(value)
  return unit ? `${text} ${unit}` : text
}
const range = (values, zero) => {
  const low = Math.min(...values, ...(zero ? [0] : []))
  const high = Math.max(...values, ...(zero ? [0] : []))
  return low === high ? [low, low + 1] : [low, high]
}
const place = (value, [low, high]) => (value - low) / (high - low)

const dot = index =>
  jsx('i', { style: { width: '.6rem', height: '.6rem', borderRadius: '50%', background: color(index), display: 'inline-block' } })

const legend = names =>
  div('flex flex-wrap gap-4', ...names.map((name, i) => el('span', { key: name, className: 'inline-flex items-center gap-1.5' }, dot(i), name)))

// --- figures -------------------------------------------------------------------

function table(columns, rows, mark) {
  const cell = (tag, value, i) =>
    el(tag, { key: i, className: 'py-1 pr-3 text-left align-top', style: { borderBottom: `1px solid ${rule}` } }, value)
  return div(
    'overflow-x-auto',
    el(
      'table',
      { className: 'w-full border-collapse text-sm' },
      el('thead', {}, el('tr', {}, ...columns.map((c, i) => cell('th', c, i)))),
      el('tbody', {}, ...rows.map((row, at) =>
        el('tr', { key: at, 'aria-current': mark === at + 1 || undefined, className: cn(mark === at + 1 && 'font-semibold bg-(--ui-bg-editor)') },
          ...row.map((value, i) => cell('td', value, i)))))
    )
  )
}

const values = (columns, rows) =>
  el('details', {}, el('summary', { className: cn('cursor-pointer text-xs', muted) }, 'The values as a table'), table(columns, rows))

function bars({ items, series, unit, mark }) {
  const scale = range(items.flatMap(item => item.values), true)
  const zero = place(0, scale)
  return div(
    'flex flex-col gap-2',
    series ? legend(series) : null,
    ...items.map((item, at) =>
      el('div', {
        key: at,
        className: cn('grid items-center gap-2', mark === item.label && 'font-bold'),
        style: { gridTemplateColumns: 'minmax(5rem,30%) minmax(0,1fr)' }
      },
        el('span', { className: 'break-words' }, item.label),
        div('', ...item.values.map((value, i) =>
          el('div', { key: i, className: 'flex items-center gap-2' },
            el('div', { className: 'relative flex-1', style: { height: '.8rem' } },
              jsx('i', {
                style: {
                  position: 'absolute', top: 0, bottom: 0, minWidth: 1, borderRadius: 2, background: color(i),
                  left: `${Math.min(place(value, scale), zero) * 100}%`,
                  width: `${Math.abs(place(value, scale) - zero) * 100}%`
                }
              })),
            el('span', { className: 'tabular-nums', style: { minWidth: '5rem' } }, num(value, unit)))))))
  )
}

const W = 480, LEFT = 56, RIGHT = 464, TOP = 16, BOTTOM = 196
const svgText = (x, y, anchor, text, key) =>
  el('text', { key, x, y, textAnchor: anchor, style: { fill: 'var(--ui-text-tertiary)', fontSize: 12 } }, text)

const levels = ([low, high], unit) =>
  [0, 0.5, 1].flatMap(at => {
    const y = BOTTOM - at * (BOTTOM - TOP)
    return [
      jsx('line', { x1: LEFT, x2: RIGHT, y1: y, y2: y, style: { stroke: rule } }, `l${at}`),
      svgText(LEFT - 6, y + 4, 'end', num(low + at * (high - low), at === 1 ? unit : undefined), `t${at}`)
    ]
  })

const chart = (label, ...children) =>
  el('svg', { role: 'img', 'aria-label': label, viewBox: `0 0 ${W} 220`, className: 'w-full overflow-visible', style: { maxWidth: '40rem' } }, ...children)

function lines({ x: xs, series, unit }, label) {
  const scale = range(series.flatMap(line => line.values))
  const x = at => LEFT + (at / (xs.length - 1)) * (RIGHT - LEFT)
  const y = v => BOTTOM - place(v, scale) * (BOTTOM - TOP)
  const last = xs.length - 1
  const step = Math.max(1, Math.ceil(last / 4))
  const labelled = [...xs.keys()].filter(at => at % step === 0 && last - at >= step / 2)
  return div(
    'flex flex-col gap-1',
    legend(series.map(line => line.name)),
    chart(
      label,
      ...levels(scale, unit),
      ...series.map((line, i) =>
        el('g', { key: line.name },
          jsx('polyline', { points: line.values.map((v, at) => `${x(at)},${y(v)}`).join(' '), style: { fill: 'none', stroke: color(i), strokeWidth: 2 } }),
          ...line.values.map((v, at) => jsx('circle', { cx: x(at), cy: y(v), r: 3, style: { fill: color(i) } }, at)))),
      ...[...labelled, last].map(at => svgText(x(at), BOTTOM + 18, at === 0 ? 'start' : at === last ? 'end' : 'middle', xs[at], `x${at}`))
    ),
    values(['', ...series.map(line => line.name)], xs.map((name, at) => [name, ...series.map(line => num(line.values[at], unit))]))
  )
}

function scatter({ x: xName, y: yName, points }, label) {
  const across = range(points.map(p => p.x))
  const up = range(points.map(p => p.y))
  return div(
    'flex flex-col gap-1',
    div(cn('text-xs', muted), `↑ ${yName}`),
    chart(
      label,
      ...levels(up),
      ...points.map((p, i) => {
        const x = LEFT + 16 + place(p.x, across) * (RIGHT - LEFT - 32)
        const y = BOTTOM - place(p.y, up) * (BOTTOM - TOP)
        const side = x > W / 2 ? -1 : 1
        return el('g', { key: i },
          jsx('circle', { cx: x, cy: y, r: 5, style: { fill: color(0) } }),
          svgText(x + 8 * side, y - 6, side < 0 ? 'end' : 'start', p.label))
      }),
      svgText(LEFT + 16, BOTTOM + 18, 'start', num(across[0]), 'low'),
      svgText(RIGHT - 16, BOTTOM + 18, 'end', num(across[1]), 'high')
    ),
    div(cn('text-xs text-right', muted), `${xName} →`),
    values(['', xName, yName], points.map(p => [p.label, num(p.x), num(p.y)]))
  )
}

function figure(spec, label) {
  if (spec.kind === 'table') return table(spec.columns, spec.rows, spec.mark)
  if (spec.kind === 'bars') return bars(spec)
  if (spec.kind === 'lines') return lines(spec, label)
  if (spec.kind === 'scatter') return scatter(spec, label)
  return div('flex flex-wrap gap-6', ...spec.items.map((item, i) =>
    el('div', { key: i }, div('text-3xl font-semibold leading-tight', item.value), div(cn('text-sm', muted), item.label))))
}

const Explanation = ({ args }) =>
  el('article', { className: 'flex flex-col gap-4' },
    el('header', {}, el('strong', {}, args.title), el('p', { className: 'text-[1.05em]' }, args.answer)),
    ...args.blocks.map((block, i) =>
      el('section', { key: i, className: 'flex min-w-0 flex-col gap-1.5' },
        el('h4', { className: 'font-semibold' }, block.heading),
        el('p', { className: cn('text-sm', muted) }, block.takeaway),
        figure(block.figure, block.takeaway))),
    args.notes
      ? el('details', {},
          el('summary', { className: cn('cursor-pointer text-sm', muted) }, 'How this is known'),
          el('ul', { className: 'list-disc pl-5 text-sm' }, ...args.notes.map((note, i) => el('li', { key: i }, note))))
      : null)

// --- choices -------------------------------------------------------------------

function radar(criteria, option, index) {
  const at = (i, r) => {
    const angle = -Math.PI / 2 + (i * 2 * Math.PI) / criteria.length
    return [Math.cos(angle) * r, Math.sin(angle) * r]
  }
  const shape = r => criteria.map((_, i) => at(i, r(i)).join(',')).join(' ')
  // The graph sits in a box that is always there (a transparent 2px border, so nothing moves) and turns white while its
  // option is hovered or picked: see `GRAPH_BOX`.
  return el('div', { className: 'viz-graph', style: { border: '2px solid transparent', borderRadius: 8, padding: 4 } }, el('svg', {
    role: 'img',
    'aria-label': criteria.map((c, i) => `${c} ${option.scores[i]}`).join(', '),
    viewBox: '-150 -88 300 176',
    className: 'w-full overflow-visible'
  },
    ...[20, 40, 60].map(r => jsx('polygon', { points: shape(() => r), style: { fill: 'none', stroke: rule } }, r)),
    jsx('polygon', { points: shape(i => option.scores[i] * 12), style: { fill: color(index), fillOpacity: 0.22, stroke: color(index), strokeWidth: 2 } }),
    ...criteria.map((criterion, i) => {
      const [x, y] = at(i, 72)
      return svgText(x, y + 4, Math.abs(x) < 5 ? 'middle' : x > 0 ? 'start' : 'end', criterion, criterion)
    })))
}

const GRAPH_BOX = '.viz-option:hover .viz-graph, .viz-option[aria-pressed=true] .viz-graph { border-color: #fff !important }'

const optionName = (option, index) =>
  el('span', { className: 'inline-flex flex-wrap items-center gap-1.5' },
    dot(index),
    el('b', {}, option.name),
    option.default
      ? el('em', { className: 'rounded-full px-1.5 text-xs not-italic', style: { border: `1px solid ${rule}`, color: color(0) } }, 'Default')
      : null)

function optionButton(option, index, picked, onPick, extra) {
  const on = picked === option.name
  return el('button', {
    key: option.name,
    type: 'button',
    'aria-pressed': on,
    onClick: () => onPick(option.name),
    className: 'viz-option flex cursor-pointer flex-col gap-1.5 rounded-lg p-2 text-left break-words',
    style: { border: `1px solid ${on ? color(index) : rule}`, boxShadow: on ? `0 0 0 1px ${color(index)}` : 'none' }
  }, optionName(option, index), extra)
}

function grid({ criteria, options }, picked, onPick) {
  const levelsOf = axis => [...new Set(options.map(o => o.scores[axis]))].sort((a, b) => a - b)
  const up = levelsOf(0)
  const across = levelsOf(1)
  const cells = []
  for (let row = 1; row <= up.length; row++) {
    for (let column = 1; column <= across.length; column++) {
      cells.push(el('div', {
        key: `${row}/${column}`,
        className: 'flex min-w-0 flex-col justify-center gap-1.5 p-1',
        style: { gridArea: `${row} / ${column}`, borderTop: `1px dashed ${rule}`, borderRight: `1px dashed ${rule}` }
      }, ...options.map((o, i) =>
        up.length - up.indexOf(o.scores[0]) === row && across.indexOf(o.scores[1]) + 1 === column
          ? optionButton(o, i, picked, onPick)
          : null)))
    }
  }
  return el('div', {},
    div(cn('text-xs', muted), `↑ ${criteria[0]}`),
    el('div', {
      className: 'grid',
      style: {
        gridTemplateRows: `repeat(${up.length}, minmax(3.5rem, auto))`,
        gridTemplateColumns: `repeat(${across.length}, minmax(0, 1fr))`,
        borderBottom: `2px solid ${rule}`,
        borderLeft: `2px solid ${rule}`
      }
    }, ...cells),
    div(cn('text-xs text-right', muted), `${criteria[1]} →`))
}

const oneLine = text => text.replace(/\s*\n\s*/g, ' ').trim()
const replyOf = a => (!a ? null : 'name' in a ? { name: a.name } : a.other.trim() ? { other: a.other.trim() } : null)

function Choice({ id, questions, sent, sessionId }) {
  const [answers, setAnswers] = useState(() => (sent ? sent.slice() : questions.map(() => null)))
  const [sentAs, setSentAs] = useState(() => (sent ? JSON.stringify(sent.map(replyOf)) : null))
  const replies = answers.map(replyOf)
  const done = JSON.stringify(replies) === sentAs
  const set = (at, answer) => setAnswers(held => held.map((a, i) => (i === at ? answer : a)))

  const confirm = () => {
    const lines = replies.map((a, i) =>
      `${i + 1}. ${oneLine(questions[i].question)} ${'name' in a ? `Go with: ${a.name}` : `Something else: ${oneLine(a.other)}`}`)
    if (host.composer?.submit?.(sessionId ?? null, `Visualize ${id}:\n${lines.join('\n')}`) === false) {
      host.notify?.({ kind: 'warning', message: 'Open that chat to send it' })
      return
    }
    setSentAs(JSON.stringify(replies))
  }

  return div(
    'flex flex-col gap-4',
    el('style', {}, GRAPH_BOX),
    ...questions.map((question, at) => {
      const answer = answers[at]
      const picked = answer && 'name' in answer ? answer.name : null
      const pick = name => set(at, { name })
      return el('section', { key: at, className: 'flex flex-col gap-2.5' },
        el('strong', {}, question.question),
        question.criteria.length === 2
          ? grid(question, picked, pick)
          : el('div', { className: 'grid gap-2', style: { gridTemplateColumns: 'repeat(auto-fit, minmax(13rem, 1fr))' } },
              ...question.options.map((o, i) => optionButton(o, i, picked, pick, radar(question.criteria, o, i)))),
        jsx(Input, {
          'aria-label': `Something else: ${question.question}`,
          maxLength: 2000,
          placeholder: 'Something else…',
          value: answer && 'other' in answer ? answer.other : '',
          onChange: event => set(at, { other: event.target.value })
        }),
        el('details', {},
          el('summary', { className: cn('cursor-pointer text-sm', muted) }, 'Pros and cons'),
          ...question.options.map(o =>
            el('p', { key: o.name, className: 'mt-2 text-sm' },
              el('b', {}, o.name), jsx('br', {}), `Gets: ${o.gets}`, jsx('br', {}),
              el('span', { className: muted }, `Gives up: ${o.gives}`)))))
    }),
    div('flex items-center gap-3',
      jsx(Button, { type: 'button', disabled: done || replies.includes(null), onClick: confirm, children: 'Confirm' }),
      el('output', { className: cn('text-sm', muted) }, done ? 'Sent' : '')))
}

// --- the card ------------------------------------------------------------------

function Card({ id, sessionId }) {
  const [state, setState] = useState({ card: null, error: null })
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    let live = true
    setState({ card: null, error: null })
    rest(`/card?id=${id}`).then(
      card => live && setState({ card, error: null }),
      error => live && setState({ card: null, error })
    )
    return () => {
      live = false
    }
  }, [id, attempt])

  if (state.error) {
    const gone = /\b404\b|no such card/i.test(String(state.error?.message ?? state.error))
    return div(cn('my-2 text-sm', muted),
      gone ? 'This card is no longer kept on the host.' : 'The card couldn’t be loaded.',
      gone ? null : el('button', { className: 'ml-2 underline', type: 'button', onClick: () => setAttempt(attempt + 1) }, 'Try again'))
  }
  if (!state.card) return div(cn('my-2 text-sm', muted), 'Loading…')

  const { kind, args, sent } = state.card
  return el('div', { className: 'my-2 w-full', style: { maxWidth: '48rem' }, 'data-visualize': kind },
    kind === 'choose'
      ? jsx(Choice, { id, questions: args.questions, sent, sessionId })
      : jsx(Explanation, { args }))
}

export default {
  id: 'visualize',
  name: 'Visualize',
  register(ctx) {
    rest = ctx.rest
    const seen = () => ctx.rest('/seen', { method: 'POST' }).catch(() => {})
    seen()
    ctx.setInterval(seen, SEEN_EVERY_MS)
    // Turned off: the tools go back to `::preview` rather than write a line nothing draws.
    ctx.onDispose(() => ctx.rest('/seen?gone=true', { method: 'POST' }).catch(() => {}))

    ctx.register({
      id: 'card',
      area: TRANSCRIPT_DIRECTIVE_AREA,
      data: {
        name: 'visualize',
        render: ({ attrs, sessionId }) =>
          CARD_ID.test(attrs?.id ?? '') ? jsx(Card, { id: attrs.id, sessionId }, attrs.id) : null
      }
    })
  }
}
