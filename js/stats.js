const $ = id => document.getElementById(id);
const count = n => n == null ? '—' : n.toLocaleString('en-US');
const sum = values => values.reduce((a, b) => a + b, 0);
const formatDate = (day, year = false) => new Date(day).toLocaleDateString('en-US', {
  month: 'short', day: 'numeric', year: year ? 'numeric' : undefined, timeZone: 'UTC',
});

function bytes(n) {
  const unit = Math.min(4, Math.floor(Math.log10(Math.max(1, n)) / 3));
  return `${count(+(n / 1000 ** unit).toFixed(1))} ${['B', 'KB', 'MB', 'GB', 'TB'][unit]}`;
}

function el(tag, ...children) {
  const element = document.createElement(tag);
  element.append(...children);
  return element;
}

function svg(tag, attrs, label = '') {
  const element = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const [key, value] of Object.entries(attrs)) element.setAttribute(key, value);
  if (label) element.textContent = label;
  return element;
}

function table(parent, headings, rows, bars = false) {
  if (!rows.length) {
    const empty = el('p', 'No matching requests in this period.');
    empty.className = 'note';
    parent.append(empty);
    return;
  }
  const body = el('tbody');
  const max = bars ? Math.max(...rows.map(row => row[1])) : 0;
  for (const [label, ...values] of rows) {
    const name = el('th', label);
    name.scope = 'row';
    const tr = el('tr', name, ...values.map(v => el('td', count(v))));
    if (max > 0) tr.style.setProperty('--bar', `${values[0] / max * 100}%`);
    body.append(tr);
  }
  const head = el('tr', ...headings.map(name => el('th', name)));
  parent.append(el('table', el('thead', head), body));
}

function shares(parent, name, data, unit = 'Requests', format = count) {
  const total = sum(Object.values(data));
  const rows = Object.entries(data).slice(0, 15).map(([label, n]) => {
    const percent = total ? 100 * n / total : 0;
    return [label, format(n), percent > 0 && percent < 1 ? '<1%' : `${Math.round(percent)}%`];
  });
  table(parent, [name, unit, 'Share'], rows);
}

/* One keyboard stop per chart. Arrow keys and pointer movement inspect individual UTC days. */
function chart(parent, dates, values, title, color, {format = count, peaks = [], published, max, estimatedThrough} = {}) {
  const last = dates.length - 1;
  if (!last || values.every(v => v == null)) return;
  const output = el('output');
  const label = el('span', title);
  label.className = 'label';
  const plot = svg('svg', {
    class: 'plot', tabindex: 0, role: 'slider', 'aria-label': label.textContent,
    'aria-valuemin': 0, 'aria-valuemax': last,
  });
  const figure = el('figure', el('figcaption', label, output), plot);
  figure.style.setProperty('--series', `var(--${color})`);
  parent.append(figure);

  const peak = Math.max(1, ...values);
  const base = 10 ** Math.floor(Math.log10(peak));
  const top = max || [1, 1.5, 2, 3, 4, 5, 6, 8, 10].find(n => n * base >= peak) * base;
  const left = Math.max(34, ...[top / 2, top].map(n => format(n).length * 7 + 10));
  const line = svg('line', {class: 'cursor'});
  const dot = svg('circle', {class: 'marker', r: 4});
  let width, bottom, index = last;
  const x = i => left + i * (width - left) / last;
  const y = n => bottom - n / top * (bottom - 15);

  function inspect(i, active) {
    index = Math.max(0, Math.min(last, i));
    const n = values[index];
    const prefix = dates[index] <= estimatedThrough ? '≈' : '';
    output.textContent = `${formatDate(dates[index])} · ${n == null ? 'No data' : prefix + format(n)}`;
    plot.setAttribute('aria-valuenow', index);
    plot.setAttribute('aria-valuetext', output.textContent);
    line.setAttribute('x1', x(index));
    line.setAttribute('x2', x(index));
    line.setAttribute('visibility', active ? 'visible' : 'hidden');
    dot.setAttribute('cx', x(index));
    dot.setAttribute('cy', y(n));
    dot.setAttribute('visibility', n == null ? 'hidden' : 'visible');
  }

  function draw() {
    width = plot.clientWidth - 6;
    bottom = plot.clientHeight - 24;
    if (width <= left) return;
    plot.replaceChildren();
    for (const value of [0, top / 2, top]) {
      plot.append(svg('line', {x1: left, x2: width, y1: y(value), y2: y(value)}),
                  svg('text', {x: left - 7, y: y(value) + 4, 'text-anchor': 'end'}, format(value)));
    }
    const ticks = Math.max(1, Math.min(last, Math.floor((width - left) / 72)));
    for (let i = 0; i <= ticks; i++) {
      const step = Math.round(i * last / ticks);
      const anchor = i === ticks ? 'end' : i === 0 ? 'start' : 'middle';
      plot.append(svg('text', {x: x(step), y: bottom + 18, 'text-anchor': anchor}, formatDate(dates[step])));
    }

    /* Draw separate runs so a missed day never looks like a day with zero visits. */
    let path = '', start;
    values.forEach((value, i) => {
      if (value == null) return;
      if (!path) start = x(i);
      path += `${path ? 'L' : 'M'}${x(i).toFixed(1)},${y(value).toFixed(1)}`;
      if (values[i + 1] == null || dates[i] === estimatedThrough) {
        const style = dates[i] <= estimatedThrough ? 'curve estimated' : 'curve';
        plot.append(svg('path', {class: 'area', d: `${path}L${x(i)},${bottom}H${start}Z`}),
                    svg('path', {class: style, d: path}));
        if (start === x(i)) plot.append(svg('circle', {cx: x(i), cy: y(value), r: 2, fill: 'currentColor'}));
        path = '';
      }
    });
    const marker = dates.indexOf(published);
    if (marker !== -1) {
      const rule = svg('line', {class: 'published', x1: x(marker), x2: x(marker), y1: 10, y2: bottom});
      rule.append(svg('title', {}, `Published ${formatDate(published, true)}`));
      plot.append(rule);
    }
    peaks.forEach(([i], j) => {
      const cy = Math.max(7, y(values[i]) - 11);
      plot.append(svg('circle', {class: 'marker', cx: x(i), cy, r: 10}),
                  svg('text', {class: 'number', x: x(i), y: cy + 4, 'text-anchor': 'middle'}, `${j + 1}`));
    });
    line.setAttribute('y1', 10);
    line.setAttribute('y2', bottom);
    plot.append(line, dot);
    inspect(index, plot.matches(':focus'));
  }

  function move(event) {
    const fraction = (event.clientX - plot.getBoundingClientRect().left - left) / (width - left);
    inspect(Math.round(fraction * last), true);
  }
  plot.onpointermove = move;
  plot.onpointerdown = move;
  plot.onpointerleave = event => {
    if (event.pointerType === 'mouse' && !plot.matches(':focus')) inspect(last, false);
  };
  plot.onfocus = () => inspect(index, true);
  plot.onblur = () => inspect(last, false);
  plot.onkeydown = event => {
    const next = {Home: 0, End: last, ArrowLeft: index - 1, ArrowRight: index + 1,
                  ArrowUp: index + 1, ArrowDown: index - 1}[event.key];
    if (next == null) return;
    event.preventDefault();
    inspect(next, true);
  };
  new ResizeObserver(draw).observe(plot);
}

function map(edges) {
  const locations = JSON.parse($('edges').textContent);
  const world = $('map').querySelector('svg');
  const counts = {};
  const max = Math.max(...Object.values(edges));
  let mapped = 0;
  for (const [code, visitors] of Object.entries(edges)) {
    const [city, cx, cy] = locations[code] || [code];
    const name = city === code ? code : `${city} · ${code}`;
    counts[name] = visitors;
    if (cx == null) continue;
    mapped++;
    const caption = `${name} · ${count(visitors)} visitors`;
    const circle = svg('circle', {cx, cy, r: 2 + Math.sqrt(visitors / max) * 11});
    circle.append(svg('title', {}, caption));
    circle.onpointerenter = () => { $('place').textContent = caption; };
    world.append(circle);
  }
  const overview = () => { $('place').textContent = `${mapped} Cloudflare locations mapped`; };
  world.onpointerleave = overview;
  overview();
  world.closest('figure').hidden = !mapped;
  shares($('locations'), 'Cloudflare location', counts, 'Visitors');
}

function render(data) {
  const {trends, humans, bots, links} = data;
  const {dates} = trends;
  const last = dates.at(-1);
  const gaps = dates.slice(-30).length > data.recent;
  const period = data.recent === 1 ? formatDate(last) : `last ${data.recent} ${gaps ? 'recorded ' : ''}days`;
  const when = data.recent === 1 ? `on ${period}` : `over the ${period}`;
  $('view-note').textContent = data.recent === 1 ? '' : `Views per day are averages ${when}. Each chart has its own scale.`;
  const link = path => {
    const a = el('a', links[path].title);
    const url = new URL(path, location.origin);
    if (url.origin === location.origin) a.href = url.href;
    return a;
  };
  const withLinks = rows => rows.map(([path, ...values]) => [link(path), ...values]);
  const range = data.first === last ? formatDate(last, true) : `${formatDate(data.first, true)} – ${formatDate(last, true)}`;
  const logPeriod = data.partial ? `${range} · Partial day as of ${data.partial} UTC` : `${range} · UTC`;
  $('coverage').textContent = data.earlier ? `Request logs · ${logPeriod}` : logPeriod;
  document.querySelectorAll('.period').forEach(node => { node.textContent = period; });
  const ratio = humans > 0 ? Math.round(bots / humans) : 0;
  if (ratio > 1) {
    $('ratio').append('Bots outnumbered humans by about ', el('strong', `${count(ratio)} to 1`), ` ${when}.`);
  } else {
    $('ratio').textContent = `I counted ${count(humans)} human visitors and ${count(bots)} bots ${when}.`;
  }
  /* Introduce each average once the whole window has been observed. */
  const available = (_, i) => data.visitors.Humans[i] != null;
  const headers = [formatDate(last), '7d avg.', '30d avg.', '365d avg.', data.recent === 1 ? 'Views' : 'Views / day'];
  table($('counts'), ['Visitor', ...headers.filter(available)],
        Object.entries(data.visitors).map(([name, numbers]) => [name, ...numbers.filter(available)]));
  const traffic = $('traffic');
  const daily = data.traffic || trends;
  const {estimatedThrough} = daily;
  if (estimatedThrough) {
    const note = el('p', `Dashed lines show Cloudflare estimates from ${formatDate(daily.dates[0], true)} through ${formatDate(estimatedThrough, true)}. These include bots. I started counting human readers on ${formatDate(data.first, true)}.`);
    note.className = 'note';
    traffic.before(note);
  }
  chart(traffic, daily.dates, daily.views, 'Page views · all visitors', 'slate', {estimatedThrough});
  if (data.earlier && data.days < 30) {
    const prior = data.earlier;
    chart(traffic, prior.dates, prior.visits, 'Visits · before the request logs', 'green',
          {estimatedThrough: prior.dates.at(-1)});
    const note = el('p', `Cloudflare estimates ${count(sum(prior.visits))} visits in the ${prior.dates.length} days before logging began. A direct link or a link from another site starts a visit. One person can make several visits.`);
    note.className = 'note';
    traffic.append(note);
  }
  chart(traffic, dates, trends.humans, 'Humans · daily visitors', 'blue', {peaks: data.peaks});
  if (data.peaks.length) {
    const list = el('ol');
    list.className = 'peaks';
    for (const [index, path, source] of data.peaks) {
      list.append(el('li', `${formatDate(dates[index])} · `, link(path), source ? ` · ${source} led referrals that day` : ''));
    }
    traffic.append(list);
  }
  chart(traffic, dates, trends.readers, 'Feed readers · daily visitors', 'green');
  chart(traffic, dates, trends.bots, 'Bots & suspicious browsers · daily visitors', 'rust');

  function writing(parent, rows, days) {
    table(parent, ['Post or review', 'Visitors', 'Views'], withLinks(rows), true);
    if (dates.length < 2 || !rows.length) return;
    const grid = el('div');
    grid.className = 'minis';
    parent.append(grid);
    for (const [path] of rows.slice(0, 6)) {
      chart(grid, dates.slice(-days), trends.articles[path].slice(-days), link(path), 'blue', {published: links[path].published});
    }
    const note = el('p', 'Daily human visitors to the leading pieces. A dashed line marks the publication date.');
    note.className = 'note';
    parent.append(note);
  }
  writing($('recent-posts'), data.writing, 90);
  if (data.earlier) {
    const prior = data.earlier;
    const lastDate = prior.dates.at(-1);
    const period = `${formatDate(prior.dates[0], true)} – ${formatDate(lastDate, true)}`;
    const earlier = el('details', el('summary', 'Before the request logs'));
    earlier.open = data.days < 30;
    const note = el('p', `${period} · Posts and reviews ranked by estimated page views, including bots.`);
    note.className = 'note';
    const grid = el('div');
    grid.className = 'minis';
    earlier.append(note, grid);
    for (const [path, views] of prior.writing) {
      const title = el('span', link(path), el('small', `≈${count(sum(views))} views`));
      chart(grid, prior.dates, views, title, 'slate', {estimatedThrough: lastDate});
    }
    $('recent-posts').after(earlier);
  }
  $('all-time').hidden = data.days === data.recent;
  if (!$('all-time').hidden) {
    $('history').textContent = `Counting from ${formatDate(data.first, true)}, the first day with logs.`;
    writing($('all-posts'), data.allTime, 365);
  }
  table($('sources'), ['Site', 'Visitors', 'Views'], data.referrers, true);
  table($('assistants'), ['Page', 'Fetches'], withLinks(data.ai), true);
  $('feed-date').textContent = formatDate(last, true);
  table($('subscribers'), ['Aggregators', 'Other readers', 'Total'], [[...data.feed, sum(data.feed)]]);
  table($('other-pages'), ['Page', 'Visitors', 'Views'], withLinks(data.pages), true);
  shares($('crawlers'), 'Bot', data.crawlers);
  map(data.edges);

  const delivery = $('performance');
  if (estimatedThrough) {
    const note = el('p', `The tables cover ${period}. Dashed lines show Cloudflare estimates through ${formatDate(estimatedThrough, true)}.`);
    note.className = 'note';
    delivery.append(note);
  }
  if (daily.requests) chart(delivery, daily.dates, daily.requests, 'Requests', 'blue', {estimatedThrough});
  shares(delivery, 'Cache result', data.cache);
  chart(delivery, daily.dates, daily.cache, 'Cache hit rate', 'green', {format: n => `${n}%`, max: 100, estimatedThrough});
  if (sum(data.latency)) {
    const labels = ['Under 10 ms', '10–49 ms', '50–99 ms', '100–199 ms', '200–499 ms', '500 ms or more'];
    shares(delivery, 'Time to first byte', Object.fromEntries(labels.map((label, i) => [label, data.latency[i]])));
    chart(delivery, dates, trends.p95, 'Time to first byte · 95th percentile', 'rust', {format: n => `${count(n)} ms`});
  }
  shares(delivery, 'File type', data.bytes, 'Sent', bytes);
  chart(delivery, daily.dates, daily.bytes, 'Data sent', 'slate', {format: bytes, estimatedThrough});
  $('report').hidden = false;
}

$('coverage').textContent = 'Loading the daily report…';
try {
  const response = await fetch(document.querySelector('.stats').dataset.report, {
    credentials: 'omit', referrerPolicy: 'no-referrer', signal: AbortSignal.timeout(10000),
  });
  if (response.status === 404) {
    $('coverage').textContent = 'Waiting for the first daily traffic report.';
    $('data-link').replaceWith('public data');
    $('archive').hidden = false;
  } else {
    if (!response.ok) throw new Error(`Stats unavailable (${response.status})`);
    render(await response.json());
  }
} catch (error) {
  console.error(error);
  $('coverage').textContent = 'The traffic report is temporarily unavailable.';
  $('archive').hidden = false;
}
if (location.hash) $(location.hash.slice(1))?.scrollIntoView();
