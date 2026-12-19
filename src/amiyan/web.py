"""Amiyan AI: personal finance tracker with an AI assistant (web app, works on a phone).

Run:  python -m uvicorn amiyan.web:app --host 0.0.0.0 --port 8000
Open http://localhost:8000 (or http://<computer-ip>:8000 from a phone on the same Wi-Fi).

Numbers are calculated by plain code (tools.py). The LLM is used only in the assistant,
which calls the same functions as tools. The OpenAI key stays on the server.
"""
from __future__ import annotations

import math
import os
from datetime import date, timedelta
from typing import Literal

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from .agent import run_agent
from .data import DataError
from .planner import FinanceState, NotFoundError
from .store import TransactionStore
from .tools import (find_subscriptions, get_debts, get_goals, list_subscriptions,
                    spending_series, summarize_period)

MAX_RANGE_DAYS = 366

PAGE = """<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#1f6f5c">
<title>Amiyan AI</title>
<style>
  :root { --green:#1f6f5c; --bg:#f4f5f7; --card:#fff; --line:#dde0e4; --red:#c0392b; --muted:#6b7280; }
  * { box-sizing: border-box; }
  body { font-family: system-ui, sans-serif; margin: 0; background: var(--bg); color: #1f2933; }
  header { position: sticky; top: 0; z-index: 2; padding: 12px 16px; background: var(--green); color: #fff; font-weight: 600; }
  main { max-width: 640px; margin: 0 auto; padding: 12px 12px 84px; }
  .tab { display: none; } .tab.active { display: block; }
  nav { position: fixed; bottom: 0; left: 0; right: 0; display: flex; background: #fff; border-top: 1px solid var(--line); z-index: 3; }
  nav button { flex: 1; padding: 12px 2px; border: 0; background: none; font-size: 13px; color: var(--muted); }
  nav button.active { color: var(--green); font-weight: 700; border-top: 3px solid var(--green); padding-top: 9px; }
  .card { background: var(--card); border: 1px solid var(--line); border-radius: 14px; padding: 12px; margin-bottom: 12px; }
  .card h2 { margin: 0 0 8px; font-size: 15px; }
  .grid { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
  .stat { background: #f7faf9; border-radius: 10px; padding: 8px; text-align: center; }
  .stat small { color: var(--muted); display: block; } .stat b { font-size: 16px; }
  .row { display: flex; justify-content: space-between; align-items: center; gap: 8px; padding: 6px 0; border-bottom: 1px solid #eef0f2; }
  .row:last-child { border-bottom: 0; }
  .row b { white-space: nowrap; }
  .bar { height: 8px; background: #e6f2ee; border-radius: 4px; margin: 3px 0 6px; }
  .bar > i { display: block; height: 100%; background: var(--green); border-radius: 4px; }
  .neg { color: var(--red); } .pos { color: var(--green); } .muted { color: var(--muted); font-size: 13px; }
  input, select, button.primary { font-size: 16px; padding: 10px; border: 1px solid #c9ced4; border-radius: 10px; width: 100%; margin-bottom: 8px; background: #fff; }
  button.primary { background: var(--green); color: #fff; border: 0; }
  button.ghost { font-size: 14px; padding: 6px 10px; border: 1px solid #c9ced4; border-radius: 8px; background: #fff; }
  button.del { border: 0; background: none; color: var(--muted); font-size: 18px; padding: 0 6px; }
  .two { display: flex; gap: 8px; } .two > * { flex: 1; min-width: 0; }
  .chips { display: flex; gap: 6px; flex-wrap: wrap; margin-bottom: 8px; }
  .chips button { font-size: 14px; padding: 6px 12px; border: 1px solid #c9ced4; border-radius: 16px; background: #fff; }
  .chips button.on { background: var(--green); border-color: var(--green); color: #fff; }
  .error { color: var(--red); font-size: 14px; margin: 4px 0; }
  .item { padding: 8px 0; border-bottom: 1px solid #eef0f2; } .item:last-child { border-bottom: 0; }
  .item .top { display: flex; justify-content: space-between; align-items: center; gap: 6px; }
  .item .act { display: flex; gap: 6px; margin-top: 6px; } .item .act input { margin: 0; padding: 6px 8px; font-size: 14px; }
  #log { display: flex; flex-direction: column; gap: 8px; min-height: 40vh; max-height: calc(100dvh - 230px); overflow-y: auto; margin-bottom: 8px; }
  .msg { max-width: 88%; padding: 10px 12px; border-radius: 14px; white-space: pre-wrap; line-height: 1.4; }
  .user { align-self: flex-end; background: var(--green); color: #fff; }
  .bot { align-self: flex-start; background: #fff; border: 1px solid var(--line); }
  .tools { font-size: 12px; color: var(--muted); margin-top: 4px; }
  svg text { font-size: 10px; fill: #6b7280; }
</style>
</head>
<body>
<header>Amiyan AI &middot; Әмиян</header>
<main>
  <section id="tab-home" class="tab active">
    <div class="card">
      <div class="chips" id="presets">
        <button data-p="7">7 дней</button><button data-p="30" class="on">30 дней</button>
        <button data-p="month">Месяц</button><button data-p="all">Всё время</button>
      </div>
      <div class="two"><input id="p-start" type="date"><input id="p-end" type="date"></div>
      <div id="range-error" class="error"></div>
    </div>
    <div class="grid" style="margin-bottom:12px" id="stats"></div>
    <div class="card"><h2>Траты по дням</h2><div id="chart"></div><div class="muted" id="chart-note"></div></div>
    <div class="card"><h2>На что уходят деньги</h2><div id="cats"></div></div>
    <div class="card">
      <h2>Быстро добавить</h2>
      <div class="two"><select id="q-kind"><option value="expense">Расход</option><option value="income">Доход</option></select>
      <input id="q-amount" type="number" min="1" step="any" placeholder="Сумма, ₸"></div>
      <div class="chips" id="q-cats"></div>
      <input id="q-merchant" placeholder="Где / от кого (необязательно)" maxlength="60">
      <button class="primary" id="q-add">Записать на сегодня</button>
      <div id="q-error" class="error"></div>
    </div>
    <div class="card"><h2>Ближайшие платежи</h2><div id="upcoming"></div></div>
    <div class="card"><h2>Прогноз остатка</h2>
      <div class="two"><input id="balance" type="number" min="0" placeholder="Баланс сейчас, ₸"><input id="days" type="number" min="1" max="90" value="30"></div>
      <button class="primary" id="forecast-btn">Рассчитать</button><div id="forecast"></div></div>
    <button class="primary" id="advice-btn">Получить советы от ИИ</button>
  </section>

  <section id="tab-ops" class="tab">
    <div class="card">
      <h2>Новая операция</h2>
      <form id="op-form">
        <div class="two"><select id="op-kind"><option value="expense">Расход</option><option value="income">Доход</option></select>
        <input id="op-amount" type="number" min="1" step="any" placeholder="Сумма, ₸" required></div>
        <input id="op-merchant" placeholder="Где / от кого (например, Magnum)" maxlength="60" required>
        <input id="op-category" list="cats-list" placeholder="Категория" maxlength="30" value="other" required>
        <datalist id="cats-list"></datalist>
        <input id="op-date" type="date" required>
        <button class="primary">Добавить</button>
        <div id="op-error" class="error"></div>
      </form>
    </div>
    <div class="card"><h2>Последние операции</h2><div id="ops"></div></div>
  </section>

  <section id="tab-plans" class="tab">
    <div class="card"><h2>Мои подписки</h2><div id="subs-list"></div>
      <form id="sub-form"><input id="s-name" placeholder="Название (Netflix)" maxlength="60" required>
        <div class="two"><input id="s-amount" type="number" min="1" step="any" placeholder="Сумма, ₸" required>
        <input id="s-interval" type="number" min="7" max="365" value="30" title="Раз в N дней" required></div>
        <input id="s-next" type="date" required><button class="primary">Добавить подписку</button><div class="error" id="s-error"></div></form>
      <div class="muted">Платёж раз в N дней; дата — ближайший платёж.</div></div>
    <div class="card"><h2>Долги</h2><div id="debts-list"></div>
      <form id="debt-form"><input id="d-person" placeholder="Кто (имя)" maxlength="60" required>
        <div class="two"><select id="d-dir"><option value="i_owe">Я должен</option><option value="owed_to_me">Мне должны</option></select>
        <input id="d-total" type="number" min="1" step="any" placeholder="Сумма, ₸" required></div>
        <input id="d-due" type="date" title="Срок (необязательно)"><button class="primary">Добавить долг</button><div class="error" id="d-error"></div></form></div>
    <div class="card"><h2>Цели накоплений</h2><div id="goals-list"></div>
      <form id="goal-form"><input id="g-name" placeholder="На что коплю (Ноутбук)" maxlength="60" required>
        <div class="two"><input id="g-target" type="number" min="1" step="any" placeholder="Цель, ₸" required>
        <input id="g-saved" type="number" min="0" step="any" placeholder="Уже накоплено"></div>
        <input id="g-deadline" type="date" title="Срок (необязательно)"><button class="primary">Добавить цель</button><div class="error" id="g-error"></div></form></div>
  </section>

  <section id="tab-chat" class="tab">
    <div id="log"></div>
    <form id="chat-form" class="two">
      <input id="chat-text" placeholder="Например: как мне сэкономить?" autocomplete="off" maxlength="1000" style="margin:0">
      <button class="primary" style="width:auto;margin:0">Отправить</button>
    </form>
  </section>
</main>
<nav>
  <button data-tab="home" class="active">Главная</button>
  <button data-tab="ops">Операции</button>
  <button data-tab="plans">Планы</button>
  <button data-tab="chat">Ассистент</button>
</nav>
<script>
const $ = (id) => document.getElementById(id);
const NS = 'http://www.w3.org/2000/svg';
const CATS = ['groceries', 'food', 'transport', 'health', 'subscriptions', 'utilities', 'entertainment', 'other'];
const fmt = (n) => new Intl.NumberFormat('ru-RU', {maximumFractionDigits: 0}).format(n) + ' ₸';
const parseDay = (s) => { const [y, m, d] = s.split('-').map(Number); return new Date(Date.UTC(y, m - 1, d)); };
const iso = (d) => d.toISOString().slice(0, 10);
const addDays = (s, n) => { const d = parseDay(s); d.setUTCDate(d.getUTCDate() + n); return iso(d); };
const t0 = new Date();
const today = t0.getFullYear() + '-' + String(t0.getMonth() + 1).padStart(2, '0') + '-' + String(t0.getDate()).padStart(2, '0');
function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; }
async function api(path, opts) {
  const res = await fetch(path, opts);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Проверьте введённые данные');
  return data;
}
const post = (path, body) => api(path, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
function row(left, right, rightCls) {
  const r = el('div', 'row'); r.appendChild(el('span', '', left)); r.appendChild(el('b', rightCls || '', right)); return r;
}
function showTab(name) {
  document.querySelectorAll('nav button').forEach((x) => x.classList.toggle('active', x.dataset.tab === name));
  document.querySelectorAll('.tab').forEach((t) => t.classList.toggle('active', t.id === 'tab-' + name));
}
document.querySelectorAll('nav button').forEach((b) => b.addEventListener('click', () => showTab(b.dataset.tab)));

/* ---------------- home ---------------- */
let range = {latest: today, first: today};

function drawChart(series) {
  const box = $('chart'); box.replaceChildren();
  const pts = series.points, W = 340, H = 120;
  const max = Math.max(1, ...pts.map((p) => p.spent));
  const svg = document.createElementNS(NS, 'svg');
  svg.setAttribute('viewBox', '0 0 ' + W + ' ' + (H + 18)); svg.setAttribute('width', '100%');
  const bw = W / pts.length;
  pts.forEach((p, i) => {
    const h = Math.round(p.spent / max * H);
    const r = document.createElementNS(NS, 'rect');
    r.setAttribute('x', i * bw + 0.5); r.setAttribute('y', H - h); r.setAttribute('width', Math.max(1, bw - 1));
    r.setAttribute('height', Math.max(h, p.spent > 0 ? 1 : 0)); r.setAttribute('rx', 2); r.setAttribute('fill', '#1f6f5c');
    const title = document.createElementNS(NS, 'title'); title.textContent = p.label + ': ' + fmt(p.spent);
    r.appendChild(title); svg.appendChild(r);
  });
  [[0, 'start', pts[0].label], [W, 'end', pts[pts.length - 1].label]].forEach(([x, anchor, label]) => {
    const t = document.createElementNS(NS, 'text'); t.setAttribute('x', x); t.setAttribute('y', H + 13);
    t.setAttribute('text-anchor', anchor); t.textContent = label.slice(5); svg.appendChild(t);
  });
  box.appendChild(svg);
  $('chart-note').textContent = (series.unit === 'week' ? 'Каждый столбик — неделя. ' : 'Каждый столбик — день. ') +
    'Максимум: ' + fmt(max) + '.';
}

async function loadHome() {
  $('range-error').textContent = '';
  const start = $('p-start').value, end = $('p-end').value;
  let data;
  try {
    data = await api('/api/overview' + (start && end ? '?start=' + start + '&end=' + end : ''));
  } catch (e) { $('range-error').textContent = e.message; return; }
  range = {latest: data.latest, first: data.first};
  $('p-start').value = data.start; $('p-end').value = data.end;
  const s = data.summary;
  const stats = $('stats'); stats.replaceChildren();
  [['Расходы', fmt(s.expenses), 'neg'], ['Доходы', fmt(s.income), 'pos'],
   ['Остаток за период', fmt(s.net), s.net < 0 ? 'neg' : 'pos'],
   ['Норма сбережений', s.savings_rate_percent === null ? '—' : s.savings_rate_percent + ' %', s.savings_rate_percent !== null && s.savings_rate_percent < 0 ? 'neg' : 'pos']
  ].forEach(([t, v, c]) => { const x = el('div', 'stat'); x.appendChild(el('small', '', t)); x.appendChild(el('b', c, v)); stats.appendChild(x); });
  drawChart(data.series);

  const cats = $('cats'); cats.replaceChildren();
  const entries = Object.entries(s.by_category);
  if (!entries.length) cats.appendChild(el('div', 'muted', 'За этот период расходов нет'));
  else {
    const max = Math.max(...entries.map(([, v]) => v));
    entries.forEach(([name, value]) => {
      cats.appendChild(row(name, fmt(value) + ' · ' + Math.round(value / s.expenses * 100) + '%'));
      const bar = el('div', 'bar'); const fill = el('i'); fill.style.width = Math.round(value / max * 100) + '%';
      bar.appendChild(fill); cats.appendChild(bar);
    });
  }
  const up = $('upcoming'); up.replaceChildren();
  if (!data.upcoming.length) up.appendChild(el('div', 'muted', 'В ближайшие 14 дней платежей по вашим подпискам нет'));
  data.upcoming.forEach((u) => up.appendChild(row(u.date.slice(5) + ' · ' + u.name, fmt(u.amount), 'neg')));
}

document.querySelectorAll('#presets button').forEach((b) => b.addEventListener('click', () => {
  document.querySelectorAll('#presets button').forEach((x) => x.classList.toggle('on', x === b));
  const p = b.dataset.p, end = range.latest;
  let start;
  if (p === 'month') start = end.slice(0, 8) + '01';
  else if (p === 'all') start = range.first < addDays(end, -365) ? addDays(end, -365) : range.first;
  else start = addDays(end, -(Number(p) - 1));
  $('p-start').value = start; $('p-end').value = end; loadHome();
}));
$('p-start').addEventListener('change', () => { document.querySelectorAll('#presets button').forEach((x) => x.classList.remove('on')); loadHome(); });
$('p-end').addEventListener('change', () => { document.querySelectorAll('#presets button').forEach((x) => x.classList.remove('on')); loadHome(); });

let quickCat = 'groceries';
CATS.forEach((c) => {
  const b = el('button', c === quickCat ? 'on' : '', c); b.type = 'button';
  b.addEventListener('click', () => { quickCat = c; document.querySelectorAll('#q-cats button').forEach((x) => x.classList.toggle('on', x === b)); });
  $('q-cats').appendChild(b);
  const o = el('option', '', c); $('cats-list').appendChild(o);
});
$('q-add').addEventListener('click', async () => {
  $('q-error').textContent = '';
  const kind = $('q-kind').value, amount = Number($('q-amount').value);
  const category = kind === 'income' ? 'income' : quickCat;
  try {
    await post('/api/transactions', {date: today, kind, amount, merchant: $('q-merchant').value.trim() || (kind === 'income' ? 'Доход' : category), category});
    $('q-amount').value = ''; $('q-merchant').value = '';
    document.querySelectorAll('#presets button').forEach((x) => x.classList.remove('on'));
    $('p-start').value = ''; $('p-end').value = '';
    await loadHome(); await loadOps();
  } catch (e) { $('q-error').textContent = e.message; }
});

$('forecast-btn').addEventListener('click', async () => {
  const out = $('forecast'); out.replaceChildren();
  const balance = $('balance').value, days = $('days').value;
  if (balance === '') { out.appendChild(el('div', 'error', 'Укажите баланс сейчас')); return; }
  try {
    const d = await api('/api/forecast?days=' + encodeURIComponent(days) + '&balance=' + encodeURIComponent(balance));
    if (d.error) { out.appendChild(el('div', 'error', d.error)); return; }
    out.appendChild(row('Через ' + d.days + ' дн. останется', fmt(d.expected_balance), d.expected_balance < 0 ? 'neg' : 'pos'));
    out.appendChild(row('Обычные траты', '−' + fmt(d.breakdown.variable_spending)));
    out.appendChild(row('Ожидаемые доходы', '+' + fmt(d.breakdown.expected_income)));
    out.appendChild(row('Регулярные платежи', '−' + fmt(d.breakdown.recurring_payments)));
    d.assumptions.forEach((a) => out.appendChild(el('div', 'muted', '• ' + a)));
  } catch (e) { out.appendChild(el('div', 'error', e.message)); }
});

/* ---------------- operations ---------------- */
async function loadOps() {
  const data = await api('/api/transactions?limit=40');
  const box = $('ops'); box.replaceChildren();
  data.transactions.forEach((t) => box.appendChild(row(t.date + ' · ' + t.merchant + ' (' + t.category + ')',
    (t.amount > 0 ? '+' : '') + fmt(t.amount), t.amount < 0 ? 'neg' : 'pos')));
}
$('op-date').value = today;
$('op-form').addEventListener('submit', async (e) => {
  e.preventDefault(); $('op-error').textContent = '';
  try {
    await post('/api/transactions', {date: $('op-date').value, kind: $('op-kind').value, amount: Number($('op-amount').value),
      merchant: $('op-merchant').value, category: $('op-category').value});
    $('op-amount').value = ''; $('op-merchant').value = '';
    await loadOps(); await loadHome();
  } catch (err) { $('op-error').textContent = err.message; }
});

/* ---------------- plans: subscriptions, debts, goals ---------------- */
function itemActions(kind, id, label, onDone) {
  const wrap = el('div', 'act');
  const input = el('input'); input.type = 'number'; input.min = '1'; input.placeholder = label + ', ₸';
  const btn = el('button', 'ghost', label); btn.type = 'button';
  btn.addEventListener('click', async () => {
    try { await post('/api/plans/' + kind + '/' + id + '/' + (kind === 'debts' ? 'pay' : 'contribute'), {amount: Number(input.value)}); await loadPlans(); }
    catch (e) { alert(e.message); }
  });
  wrap.appendChild(input); wrap.appendChild(btn); return wrap;
}
function delBtn(kind, id) {
  const b = el('button', 'del', '×'); b.title = 'Удалить'; b.type = 'button';
  b.addEventListener('click', async () => {
    try { await api('/api/plans/' + kind + '/' + id, {method: 'DELETE'}); await loadPlans(); await loadHome(); } catch (e) { alert(e.message); }
  });
  return b;
}
function progress(percent) { const bar = el('div', 'bar'); const f = el('i'); f.style.width = percent + '%'; bar.appendChild(f); return bar; }

async function loadPlans() {
  const data = await api('/api/plans');
  const subs = $('subs-list'); subs.replaceChildren();
  if (!data.subscriptions.manual.length) subs.appendChild(el('div', 'muted', 'Подписок пока нет'));
  data.subscriptions.manual.forEach((s) => {
    const item = el('div', 'item'), top = el('div', 'top');
    top.appendChild(el('span', '', s.name + ' · раз в ' + s.interval_days + ' дн. · след. ' + s.next_date.slice(5)));
    const right = el('span'); right.appendChild(el('b', 'neg', fmt(s.amount))); right.appendChild(delBtn('subscriptions', s.id)); top.appendChild(right);
    item.appendChild(top); subs.appendChild(item);
  });
  if (data.subscriptions.manual.length) subs.appendChild(el('div', 'muted', 'В месяц: ≈ ' + fmt(data.subscriptions.manual_monthly_total)));
  if (data.subscriptions.detected.length) {
    subs.appendChild(el('div', 'muted', 'Найдены автоматически в операциях (решаете вы, нужны ли они):'));
    data.subscriptions.detected.forEach((s) => subs.appendChild(row(s.merchant + ' · раз в ' + s.interval_days + ' дн.', fmt(s.amount))));
  }

  const debts = $('debts-list'); debts.replaceChildren();
  if (!data.debts.debts.length) debts.appendChild(el('div', 'muted', 'Долгов нет'));
  data.debts.debts.forEach((d) => {
    const item = el('div', 'item'), top = el('div', 'top');
    top.appendChild(el('span', '', (d.direction === 'i_owe' ? 'Я должен: ' : 'Мне должен: ') + d.person + (d.due_date ? ' · до ' + d.due_date : '')));
    const right = el('span'); right.appendChild(el('b', d.direction === 'i_owe' ? 'neg' : 'pos', fmt(d.remaining) + ' из ' + fmt(d.total))); right.appendChild(delBtn('debts', d.id)); top.appendChild(right);
    item.appendChild(top);
    item.appendChild(progress(Math.round(d.paid / d.total * 100)));
    if (d.remaining > 0) item.appendChild(itemActions('debts', d.id, 'Внести платёж'));
    debts.appendChild(item);
  });
  if (data.debts.debts.length) debts.appendChild(el('div', 'muted', 'Я должен всего: ' + fmt(data.debts.i_owe_remaining) + ' · Мне должны: ' + fmt(data.debts.owed_to_me_remaining)));

  const goals = $('goals-list'); goals.replaceChildren();
  if (!data.goals.goals.length) goals.appendChild(el('div', 'muted', 'Целей пока нет'));
  data.goals.goals.forEach((g) => {
    const item = el('div', 'item'), top = el('div', 'top');
    top.appendChild(el('span', '', g.name + (g.deadline ? ' · до ' + g.deadline : '')));
    const right = el('span'); right.appendChild(el('b', 'pos', fmt(g.saved) + ' из ' + fmt(g.target))); right.appendChild(delBtn('goals', g.id)); top.appendChild(right);
    item.appendChild(top); item.appendChild(progress(g.percent));
    if (g.done) item.appendChild(el('div', 'muted', 'Цель достигнута!'));
    else {
      if (g.monthly_needed) item.appendChild(el('div', 'muted', 'Чтобы успеть, откладывайте ≈ ' + fmt(g.monthly_needed) + ' в месяц'));
      if (g.overdue) item.appendChild(el('div', 'error', 'Срок уже прошёл'));
      item.appendChild(itemActions('goals', g.id, 'Пополнить'));
    }
    goals.appendChild(item);
  });
}
function planForm(formId, errId, build, path) {
  $(formId).addEventListener('submit', async (e) => {
    e.preventDefault(); $(errId).textContent = '';
    try { await post(path, build()); $(formId).reset(); await loadPlans(); await loadHome(); }
    catch (err) { $(errId).textContent = err.message; }
  });
}
planForm('sub-form', 's-error', () => ({name: $('s-name').value, amount: Number($('s-amount').value), interval_days: Number($('s-interval').value), next_date: $('s-next').value}), '/api/plans/subscriptions');
planForm('debt-form', 'd-error', () => ({person: $('d-person').value, direction: $('d-dir').value, total: Number($('d-total').value), due_date: $('d-due').value || null}), '/api/plans/debts');
planForm('goal-form', 'g-error', () => ({name: $('g-name').value, target: Number($('g-target').value), saved: Number($('g-saved').value || 0), deadline: $('g-deadline').value || null}), '/api/plans/goals');
$('s-next').value = today;

/* ---------------- assistant ---------------- */
function addMsg(cls, text, tools) {
  const div = el('div', 'msg ' + cls, text);
  if (tools && tools.length) div.appendChild(el('div', 'tools', 'tools: ' + tools.join(', ')));
  $('log').appendChild(div); $('log').scrollTop = $('log').scrollHeight;
}
const history = [];  // the conversation, sent with every request so the assistant remembers it
async function sendChat(message) {
  addMsg('user', message);
  const wait = el('div', 'msg bot muted', 'Думаю…'); $('log').appendChild(wait);
  try {
    const data = await post('/chat', {message, history: history.slice(-10)});
    history.push({role: 'user', content: message}, {role: 'assistant', content: data.answer});
    wait.remove(); addMsg('bot', data.answer, data.tools);
    if (data.tools.some((t) => t.startsWith('add_'))) { loadHome(); loadOps(); loadPlans(); }  // the assistant saved something
  } catch (err) { wait.remove(); addMsg('bot', 'Ошибка: ' + err.message); }
}
addMsg('bot', 'Привет! Я вижу ваши доходы, расходы, подписки, долги и цели. Спросите, как сэкономить или хватит ли денег до конца месяца.');
$('chat-form').addEventListener('submit', (e) => {
  e.preventDefault();
  const message = $('chat-text').value.trim();
  if (!message) return;
  $('chat-text').value = ''; sendChat(message);
});
$('advice-btn').addEventListener('click', () => {
  showTab('chat');
  sendChat('Дай советы по моим финансам за период с ' + $('p-start').value + ' по ' + $('p-end').value +
    '. Опирайся на мой доход, учти подписки, долги и цели накоплений.');
});

loadHome().catch((e) => { $('range-error').textContent = 'Ошибка: ' + e.message; });
loadOps().catch(() => {});
loadPlans().catch(() => {});
</script>
</body>
</html>
"""


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=2000)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    history: list[ChatTurn] = Field(default_factory=list, max_length=20)


class TransactionIn(BaseModel):
    date: str = Field(min_length=10, max_length=10)
    kind: Literal["expense", "income"]
    amount: float = Field(gt=0, le=1_000_000_000)
    merchant: str = Field(min_length=1, max_length=60)
    category: str = Field(min_length=1, max_length=30)


class SubscriptionIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    amount: float = Field(gt=0, le=1_000_000_000)
    interval_days: int = Field(ge=7, le=365)
    next_date: str = Field(min_length=10, max_length=10)


class DebtIn(BaseModel):
    person: str = Field(min_length=1, max_length=60)
    direction: Literal["i_owe", "owed_to_me"]
    total: float = Field(gt=0, le=1_000_000_000)
    due_date: str | None = None


class GoalIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    target: float = Field(gt=0, le=1_000_000_000)
    saved: float = Field(default=0, ge=0, le=1_000_000_000)
    deadline: str | None = None


class AmountIn(BaseModel):
    amount: float = Field(gt=0, le=1_000_000_000)


def _parse_day(value: str, label: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise HTTPException(status_code=422, detail=f"{label}: use the format YYYY-MM-DD") from None


def create_app(client=None, transactions=None, csv_path: str = "data/transactions.csv",
               model: str | None = None, log_path: str | None = "logs/tool_calls.jsonl",
               state: FinanceState | None = None, planner_path: str = "data/finance.json",
               today: date | None = None) -> FastAPI:
    """Build the app. The LLM client and the data are created lazily, so tests can inject fakes."""
    load_dotenv()
    app = FastAPI(title="Amiyan AI")

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, exc: RequestValidationError):
        # a plain message: the default one echoes the input back, which breaks for values like Infinity
        fields = sorted({str(err["loc"][-1]) for err in exc.errors() if err.get("loc")})
        return JSONResponse(status_code=422, content={"detail": "Check the fields: " + ", ".join(fields)})
    holder = {"client": client, "store": None, "state": state}

    def get_store() -> TransactionStore:
        if holder["store"] is None:
            # injected test data stays in memory only; real data is also saved to the CSV file
            holder["store"] = (TransactionStore(transactions=transactions) if transactions is not None
                               else TransactionStore(csv_path=csv_path))
        return holder["store"]

    def get_state() -> FinanceState:
        if holder["state"] is None:
            holder["state"] = FinanceState() if transactions is not None else FinanceState(path=planner_path)
        return holder["state"]

    def get_client():
        if holder["client"] is None:
            from openai import OpenAI
            holder["client"] = OpenAI()
        return holder["client"]

    def now() -> date:
        return today or date.today()

    def guarded(action):
        try:
            return action()
        except NotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except DataError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    # ------------------------------------------------------------------ pages and transactions
    @app.get("/", response_class=HTMLResponse)
    def index():
        return PAGE

    @app.get("/api/transactions")
    def list_transactions(limit: int = 30):
        items = sorted(get_store().all(), key=lambda t: t["date"], reverse=True)[:max(1, min(limit, 200))]
        return {"transactions": [{**t, "date": t["date"].isoformat()} for t in items]}

    @app.post("/api/transactions", status_code=201)
    def add_transaction(item: TransactionIn):
        record = guarded(lambda: get_store().add(item.date, item.kind, item.amount, item.merchant, item.category))
        return {**record, "date": record["date"].isoformat()}

    # ------------------------------------------------------------------ overview (home page)
    @app.get("/api/overview")
    def overview(start: str | None = None, end: str | None = None):
        items = get_store().all()
        latest = max((t["date"] for t in items), default=now())
        first = min((t["date"] for t in items), default=latest)
        end_day = _parse_day(end, "end") if end else latest
        start_day = _parse_day(start, "start") if start else end_day - timedelta(days=29)
        if start_day > end_day:
            raise HTTPException(status_code=422, detail="Start date must not be after the end date")
        if (end_day - start_day).days + 1 > MAX_RANGE_DAYS:
            raise HTTPException(status_code=422, detail=f"The period must not be longer than {MAX_RANGE_DAYS} days")
        return {
            "start": start_day.isoformat(), "end": end_day.isoformat(),
            "latest": latest.isoformat(), "first": first.isoformat(),
            "summary": summarize_period(items, start_day.isoformat(), end_day.isoformat()),
            "series": spending_series(items, start_day, end_day),
            "upcoming": get_state().upcoming(now()),
        }

    @app.get("/api/subscriptions")
    def detected_subscriptions():
        return find_subscriptions(get_store().all())

    @app.get("/api/forecast")
    def forecast(days: int, balance: float):
        from .tools import execute_tool
        if not math.isfinite(balance):
            raise HTTPException(status_code=422, detail="balance must be a finite number")
        return execute_tool("forecast_balance", {"days": days, "current_balance": balance}, get_store().all())

    # ------------------------------------------------------------------ plans: subscriptions, debts, goals
    @app.get("/api/plans")
    def plans():
        items, planner = get_store().all(), get_state()
        return {"subscriptions": list_subscriptions(items, planner),
                "debts": get_debts(items, planner), "goals": get_goals(items, planner, today=now())}

    @app.post("/api/plans/subscriptions", status_code=201)
    def add_subscription(item: SubscriptionIn):
        return guarded(lambda: get_state().add_subscription(item.name, item.amount, item.interval_days, item.next_date))

    @app.post("/api/plans/debts", status_code=201)
    def add_debt(item: DebtIn):
        return guarded(lambda: get_state().add_debt(item.person, item.direction, item.total, item.due_date))

    @app.post("/api/plans/goals", status_code=201)
    def add_goal(item: GoalIn):
        return guarded(lambda: get_state().add_goal(item.name, item.target, item.deadline, item.saved))

    @app.post("/api/plans/debts/{item_id}/pay")
    def pay_debt(item_id: int, item: AmountIn):
        return guarded(lambda: get_state().pay_debt(item_id, item.amount))

    @app.post("/api/plans/goals/{item_id}/contribute")
    def contribute(item_id: int, item: AmountIn):
        return guarded(lambda: get_state().contribute_goal(item_id, item.amount))

    @app.delete("/api/plans/{kind}/{item_id}")
    def delete_item(kind: str, item_id: int):
        guarded(lambda: get_state().delete(kind, item_id))
        return {"deleted": item_id}

    # ------------------------------------------------------------------ assistant
    @app.post("/chat")
    def chat(request: ChatRequest):
        try:
            llm = get_client()
        except Exception:  # most often: OPENAI_API_KEY is missing
            return {"answer": "The assistant is not configured: check OPENAI_API_KEY in the .env file.", "tools": []}
        result = run_agent(
            request.message,
            llm,
            get_store().all(),
            model=model or os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            log_path=log_path,
            state=get_state(),
            today=now(),
            history=[turn.model_dump() for turn in request.history],
            store=get_store(),
        )
        return {"answer": result.answer, "tools": [entry["tool"] for entry in result.log]}

    return app


app = create_app()
