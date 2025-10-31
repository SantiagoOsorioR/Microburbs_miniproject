#!/usr/bin/env python3
"""Single-file Flask app that queries the Microburbs Sandbox and displays
a small dashboard (HTML/CSS/JS embedded). No external frontend libraries.

Environment variables:
  SANDBOX_API_URL  default: https://www.microburbs.com.au/report_generator/api/suburb/properties
  SANDBOX_API_TOKEN default: test

Run: python app.py
"""
from __future__ import annotations
import os
import json
import re
from urllib import parse, request, error
from http import HTTPStatus
from typing import List, Dict, Any

from flask import Flask, request as flask_request, jsonify, render_template_string

# Minimal Flask app
app = Flask(__name__)

# Config via environment variables (use defaults when not present)
SANDBOX_API_URL = os.getenv(
    "SANDBOX_API_URL",
    "https://www.microburbs.com.au/report_generator/api/suburb/properties",
)
SANDBOX_API_TOKEN = os.getenv("SANDBOX_API_TOKEN", "test")


def parse_land_size(value: Any) -> float | None:
    """Attempt to parse a land size value from API into float (m²).
    Accepts strings like '605 m²', '605', or numeric values. Returns None when
    input is missing or non-numeric (including 'nan'/'None')."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    try:
        s = str(value).strip()
        if not s or s.lower() in ("nan", "none"):
            return None
        # Find first number with optional decimals
        m = re.search(r"([0-9]+(?:\.[0-9]+)?)", s.replace(',', ''))
        if m:
            return float(m.group(1))
    except Exception:
        pass
    return None


def normalize_result_item(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize a single raw result dict from the Sandbox to our UI shape."""
    # address: prefer area_name then attempt to fallback to address components
    address = raw.get("area_name") or ""
    if not address:
        adr = raw.get("address") or {}
        parts = [adr.get(k) for k in ("street", "sal", "state") if adr.get(k)]
        address = ", ".join(parts) if parts else "(no address)"

    price = raw.get("price")
    try:
        price = int(price) if price is not None else None
    except Exception:
        price = None

    attributes = raw.get("attributes") or {}
    beds = attributes.get("bedrooms")
    baths = attributes.get("bathrooms")
    # convert numeric-ish beds/baths to numbers when possible
    try:
        beds = int(beds) if beds is not None else None
    except Exception:
        beds = None
    try:
        baths = int(baths) if baths is not None else None
    except Exception:
        baths = None

    raw_land = attributes.get("land_size") if attributes else None
    land_size = parse_land_size(raw_land)

    ptype = raw.get("property_type") or raw.get("type") or ""
    # Normalize type capitalization
    ptype = ptype.capitalize() if isinstance(ptype, str) else ""

    return {
        "address": address,
        "price": price,
        "beds": beds,
        "baths": baths,
        "land_size": land_size,
        "type": ptype,
    }


# Deterministic mock data used when API fails or returns zero items
MOCK_ITEMS = [
    {
        "address": "1 Example St, Belmont North NSW",
        "price": 725000,
        "beds": 3,
        "baths": 2,
        "land_size": 605.0,
        "type": "House",
    },
    {
        "address": "2 Example Ave, Belmont North NSW",
        "price": 650000,
        "beds": 2,
        "baths": 1,
        "land_size": 480.0,
        "type": "Unit",
    },
    {
        "address": "3 Sample Rd, Belmont North NSW",
        "price": 820000,
        "beds": 4,
        "baths": 2,
        "land_size": 750.0,
        "type": "Townhouse",
    },
]


@app.route("/api/properties", methods=["GET"])
def api_properties():
    """Proxy endpoint that fetches data from the Sandbox and returns normalized JSON.

    Query params: suburb (required-ish), property_type (optional)
    Returns JSON shape: { items: [...], source: 'api' | 'mock' }
    """
    suburb = flask_request.args.get("suburb", "").strip()
    property_type = flask_request.args.get("property_type", "").strip()

    # Build query params as required by Sandbox API
    q = {"suburb": suburb}
    if property_type:
        q["property_type"] = property_type

    url = SANDBOX_API_URL
    if q:
        url = f"{url}?{parse.urlencode(q)}"

    headers = {
        "Authorization": f"Bearer {SANDBOX_API_TOKEN}",
        "Content-Type": "application/json",
    }

    # Use urllib to avoid extra dependencies
    req = request.Request(url, headers=headers, method="GET")
    items: List[Dict[str, Any]] = []
    source = "api"
    try:
        with request.urlopen(req, timeout=10) as resp:
            status = resp.status
            body = resp.read().decode("utf-8")
            if status != HTTPStatus.OK:
                raise error.HTTPError(url, status, "Bad status", hdrs=None, fp=None)
            data = json.loads(body)
            raw_items = data.get("results") if isinstance(data, dict) else None
            if not raw_items:
                # treat empty results as a failure that falls back to mock
                raise ValueError("No results in response")
            # Normalize each item
            for r in raw_items:
                items.append(normalize_result_item(r))
    except Exception:
        # On any failure, use deterministic mock and mark source as mock
        items = MOCK_ITEMS
        source = "mock"

    return jsonify({"items": items, "source": source})


@app.route("/", methods=["GET"])
def index():
    """Serve single-file HTML with embedded CSS and JS. The page will call
    /api/properties to fetch data and render the dashboard."""

    # Embedded HTML, CSS and JS to keep single-file requirement
    page = r"""
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>Microburbs Sandbox Dashboard</title>
  <style>
    /* Mobile-first, neutral palette with blue accents, accessible contrast */
    :root{
      --bg:#f7f9fc; --card:#ffffff; --muted:#6b7280; --accent:#1e63d6; --accent-600:#155ab8;
      --glass: rgba(255,255,255,0.6);
      --shadow: 0 6px 18px rgba(22, 34, 60, 0.08);
      --radius:12px;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, "Noto Sans", "Liberation Sans", sans-serif;
    }
    html,body{height:100%;margin:0;background:linear-gradient(180deg, var(--bg), #eef3fb);color:#0b1220}
    .container{max-width:1100px;margin:18px auto;padding:16px}
    header{display:flex;gap:12px;align-items:center;flex-wrap:wrap}
    h1{font-size:1.05rem;margin:0}
    .controls{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-top:10px}
    input[type=text], select{padding:10px 12px;border:1px solid #e6eefc;border-radius:8px;min-width:180px}
    button{background:var(--accent);color:white;border:0;padding:10px 14px;border-radius:8px;cursor:pointer}
    button:focus{outline:3px solid rgba(30,99,214,0.18)}
    .grid{display:grid;grid-template-columns:repeat(2,1fr);gap:12px;margin-top:16px}
    @media(min-width:720px){.grid{grid-template-columns:repeat(4,1fr)}}
    .card{background:var(--card);padding:12px;border-radius:var(--radius);box-shadow:var(--shadow)}
    .card h2{margin:0;font-size:1.15rem;color:var(--accent)}
    .small{font-size:.85rem;color:var(--muted)}
    .helper{font-size:.78rem;color:var(--muted);margin-top:8px}
    .table-wrap{margin-top:18px;background:var(--card);padding:8px;border-radius:10px;box-shadow:var(--shadow);overflow:auto}
    table{width:100%;border-collapse:collapse;font-size:.95rem}
    th,td{padding:10px 8px;text-align:left}
    thead th{border-bottom:2px solid #eef2ff;color:var(--muted);font-weight:600}
    tbody tr:nth-child(odd){background:#fbfcff}
    .empty{padding:18px;text-align:center;color:var(--muted)}
    .info-bar{background:#fff4db;border-left:4px solid #f6c85f;padding:10px;border-radius:8px;margin-top:12px}
    .banner{display:none}
    .banner.show{display:block}
  </style>
</head>
<body>
  <div class="container">
    <header>
      <h1>Microburbs Sandbox — Simple Dashboard</h1>
    </header>

    <section class="controls" aria-label="search controls">
      <label for="suburb" class="small">Suburb</label>
      <input id="suburb" type="text" value="Belmont North" aria-label="suburb">

      <label for="ptype" class="small">Property type</label>
      <select id="ptype" aria-label="property type">
        <option value="">All</option>
        <option value="house">house</option>
        <option value="unit">unit</option>
        <option value="townhouse">townhouse</option>
      </select>

      <button id="search">Search</button>
    </section>

    <div id="mockBanner" class="banner info-bar" role="status" aria-live="polite">Sandbox token is limited; showing sample data.</div>

    <div class="grid" id="metrics">
      <!-- Metric cards populated by JS -->
    </div>

    <div class="table-wrap" id="tableWrap">
      <table aria-live="polite">
        <thead>
          <tr><th>Address</th><th>Price</th><th>Beds</th><th>Baths</th><th>Land (m²)</th><th>Type</th></tr>
        </thead>
        <tbody id="rows">
          <tr><td colspan="6" class="empty">Enter a suburb and press Search (or Enter)</td></tr>
        </tbody>
      </table>
    </div>
  </div>

  <script>
    // Helper: format currency in en-AU
    const money = new Intl.NumberFormat('en-AU', {style:'currency', currency:'AUD'});

    // DOM refs
    const suburbInput = document.getElementById('suburb');
    const ptypeSelect = document.getElementById('ptype');
    const searchBtn = document.getElementById('search');
    const rowsEl = document.getElementById('rows');
    const metricsEl = document.getElementById('metrics');
    const mockBanner = document.getElementById('mockBanner');

    // Keyboard: support Enter key on inputs
    [suburbInput, ptypeSelect].forEach(el => el.addEventListener('keydown', (e)=>{
      if(e.key === 'Enter') { e.preventDefault(); doSearch(); }
    }));

    searchBtn.addEventListener('click', (e)=>{ e.preventDefault(); doSearch(); });

    async function doSearch(){
      const suburb = suburbInput.value.trim();
      const property_type = ptypeSelect.value;
      if(!suburb){
        rowsEl.innerHTML = '<tr><td colspan="6" class="empty">Please enter a suburb.</td></tr>';
        return;
      }
      rowsEl.innerHTML = '<tr><td colspan="6" class="empty">Loading…</td></tr>';

      try{
        const q = new URLSearchParams({suburb, property_type});
        const res = await fetch('/api/properties?'+q.toString());
        const data = await res.json();

        // Show mock banner when source is mock
        if(data.source === 'mock'){
          mockBanner.classList.add('show');
        } else {
          mockBanner.classList.remove('show');
        }

        renderTableAndMetrics(data.items || []);
      }catch(err){
        rowsEl.innerHTML = '<tr><td colspan="6" class="empty">Error fetching data.</td></tr>';
        metricsEl.innerHTML = '';
        mockBanner.classList.add('show');
        console.error(err);
      }
    }

    function renderTableAndMetrics(items){
      // Defensive: ensure array
      if(!Array.isArray(items) || items.length === 0){
        rowsEl.innerHTML = '<tr><td colspan="6" class="empty">No listings found.</td></tr>';
        metricsEl.innerHTML = '';
        return;
      }

      // Build table rows
      rowsEl.innerHTML = items.map(it => {
        const p = (it.price==null) ? '—' : money.format(it.price);
        const beds = (it.beds==null)? '—' : it.beds;
        const baths = (it.baths==null)? '—' : it.baths;
        const land = (it.land_size==null)? '—' : Number(it.land_size).toLocaleString();
        const type = it.type || '—';
        return `<tr>
          <td>${escapeHtml(it.address)}</td>
          <td>${p}</td>
          <td>${beds}</td>
          <td>${baths}</td>
          <td>${land}</td>
          <td>${escapeHtml(type)}</td>
        </tr>`;
      }).join('\n');

      // Compute metrics in JS
      const prices = items.map(i => i.price).filter(v => typeof v === 'number').sort((a,b)=>a-b);
      const count = items.length;
      const median = computeMedian(prices);
      const avgBeds = average(items.map(i=>i.beds).filter(n=>typeof n==='number'));
      const landVals = items.map(i=>i.land_size).filter(n=>typeof n==='number');
      const avgLand = average(landVals);
      const minPrice = prices.length? prices[0]:null;
      const maxPrice = prices.length? prices[prices.length-1]:null;

      // Render metric cards
      metricsEl.innerHTML = '';
      const cards = [
        {title: 'Listings', value: count, help: 'Total number of returned listings.'},
        {title: 'Median price', value: median==null? '—' : money.format(median), help: 'Median of available listing prices (AUD).'},
        {title: 'Average bedrooms', value: avgBeds==null? '—' : Number(avgBeds).toFixed(1), help: 'Mean bedrooms across listings.'},
        {title: 'Average land (m²)', value: avgLand==null? '—' : Number(avgLand).toFixed(0), help: 'Mean land size (m²), non-numeric sizes ignored.'},
      ];

      cards.forEach(c => {
        const d = document.createElement('div'); d.className='card';
        d.innerHTML = `<h2>${c.value}</h2><div class="small">${c.title}</div><div class="helper">${c.help}</div>`;
        metricsEl.appendChild(d);
      });

      // Min-Max small row
      const mm = document.createElement('div'); mm.className='card';
      mm.innerHTML = `<div class="small">Price range</div><h2>${minPrice==null? '—' : money.format(minPrice)} — ${maxPrice==null? '—' : money.format(maxPrice)}</h2><div class="helper">Minimum and maximum listing price.</div>`;
      metricsEl.appendChild(mm);
    }

    function computeMedian(sortedNums){
      if(!sortedNums || sortedNums.length===0) return null;
      const mid = Math.floor(sortedNums.length/2);
      if(sortedNums.length%2===1) return sortedNums[mid];
      return (sortedNums[mid-1]+sortedNums[mid])/2;
    }

    function average(arr){
      if(!arr || arr.length===0) return null;
      return arr.reduce((s,v)=>s+v,0)/arr.length;
    }

    // Minimal HTML-escaping to avoid injections from API content
    function escapeHtml(s){
      if(!s) return '';
      return String(s).replace(/[&<>"']/g, function(c){
        return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];
      });
    }

    // On load, perform an initial search using the prefilled suburb
    window.addEventListener('load', ()=>{ doSearch(); });
  </script>
</body>
</html>
"""

    return render_template_string(page)


if __name__ == "__main__":
    # Development server (single-file). Use environment variables to control host/port.
    host = os.getenv("FLASK_RUN_HOST", "127.0.0.1")
    port = int(os.getenv("FLASK_RUN_PORT", "5000"))
    # Flask debug off by default
    debug = os.getenv("FLASK_DEBUG", "0") in ("1", "true", "True")
    app.run(host=host, port=port, debug=debug)
