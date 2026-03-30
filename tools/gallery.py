#!/usr/bin/env python3
"""
Creative Preview Gallery — by Adam Larson (adamsportfolio.digital)
Zero-dependency local web gallery for ad campaigns.

Usage:
  python3 gallery.py                                    # defaults (../.tmp/campaigns)
  python3 gallery.py ./my-campaigns                     # custom campaigns dir
  python3 gallery.py ./campaigns --briefs ./briefs      # with briefs
  python3 gallery.py ./campaigns --port 9000            # custom port
  python3 gallery.py ./campaigns --title "My Brand"     # custom title

Expected structure inside campaigns_dir:
  [campaign_name]/
    images/[Category — WxH]/*.jpg
    prompts/[Category — WxH]/*.json  (optional)
    feedback.json                     (optional)
    ad_copy.json                      (optional)
"""

import os
import sys
import json
import glob
import re
import argparse
from datetime import datetime
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, unquote
import mimetypes

ROOT = os.path.join(os.path.dirname(__file__), '..')
CAMPAIGNS_DIR = os.path.join(ROOT, '.tmp', 'campaigns')
BRIEFS_DIR = os.path.join(ROOT, 'briefs')
PORT = 8765
TITLE = 'Creative Gallery'


def parse_folder_name(folder_name):
    """Parse 'Category Name — WxH' into (category, aspect_ratio)."""
    if '\u2014' in folder_name:
        parts = folder_name.split('\u2014', 1)
        category = parts[0].strip()
        ratio_raw = parts[1].strip()
        aspect_ratio = ratio_raw.replace('x', ':')
        return category, aspect_ratio
    return folder_name.strip(), '?'


def extract_carousel_group(category, filename):
    """Extract carousel group ID from DM Conversation filenames.
    E.g. 'B2_dm-carousel-1' -> 'B2', 'B11_editorial-shot' -> None"""
    if category == 'DM Conversation':
        m = re.match(r'^(B\d+)_', filename)
        return m.group(1) if m else None
    return None


def load_brief_data():
    """Load all display data from briefs, mapped by local image path."""
    briefs_map = {}
    if not BRIEFS_DIR:
        return briefs_map
    index_file = os.path.join(BRIEFS_DIR, '_index.json')
    if not os.path.isfile(index_file):
        return briefs_map

    with open(index_file, 'r') as f:
        index = json.load(f)

    for entry in index.get('briefs', []):
        brief_path = os.path.join(BRIEFS_DIR, entry.get('file', ''))
        if not os.path.isfile(brief_path):
            continue
        try:
            with open(brief_path, 'r') as f:
                brief = json.load(f)
            local_image = brief.get('outputs', {}).get('local_image')
            if not local_image:
                continue
            campaigns_basename = os.path.basename(CAMPAIGNS_DIR) + '/'
            if campaigns_basename in local_image:
                rel = local_image.split(campaigns_basename, 1)[1]
            elif '.tmp/campaigns/' in local_image:
                rel = local_image.split('.tmp/campaigns/', 1)[1]
            else:
                rel = local_image
            visual = brief.get('visual', {})
            briefs_map[rel] = {
                'drive_url': brief.get('outputs', {}).get('drive_url', ''),
                'copy': brief.get('copy', {}),
                'prompt': visual.get('prompt', ''),
                'negative_prompt': visual.get('negative_prompt', ''),
                'image_input': visual.get('image_input', []),
                'aspect_ratio': visual.get('api_parameters', {}).get('aspect_ratio', '?'),
            }
        except (json.JSONDecodeError, KeyError):
            pass

    return briefs_map


def scan_campaigns():
    data = {}
    if not os.path.isdir(CAMPAIGNS_DIR):
        return data

    brief_data = load_brief_data()

    for campaign in sorted(os.listdir(CAMPAIGNS_DIR)):
        campaign_path = os.path.join(CAMPAIGNS_DIR, campaign)
        if not os.path.isdir(campaign_path):
            continue

        images_root = os.path.join(campaign_path, 'images')
        prompts_root = os.path.join(campaign_path, 'prompts')
        if not os.path.isdir(images_root):
            continue

        data[campaign] = {'batches': {}}
        feedback_file = os.path.join(campaign_path, 'feedback.json')
        if os.path.isfile(feedback_file):
            with open(feedback_file, 'r') as f:
                data[campaign]['feedback'] = json.load(f)
        else:
            data[campaign]['feedback'] = {}

        ad_copy_file = os.path.join(campaign_path, 'ad_copy.json')
        ad_copy_data = {}
        if os.path.isfile(ad_copy_file):
            with open(ad_copy_file, 'r') as f:
                ad_copy_data = json.load(f)

        for category_folder in sorted(os.listdir(images_root)):
            cat_img_path = os.path.join(images_root, category_folder)
            if not os.path.isdir(cat_img_path):
                continue

            category, folder_ratio = parse_folder_name(category_folder)
            cat_prompt_path = os.path.join(prompts_root, category_folder)
            items = []

            for img_file in sorted(os.listdir(cat_img_path)):
                if not img_file.lower().endswith(('.jpg', '.jpeg', '.png', '.webp')):
                    continue

                name_no_ext = os.path.splitext(img_file)[0]
                img_rel = f"{campaign}/images/{category_folder}/{img_file}"
                img_abs = os.path.join(cat_img_path, img_file)
                try:
                    mtime = os.path.getmtime(img_abs)
                except OSError:
                    mtime = 0
                prompt_data = None

                if os.path.isdir(cat_prompt_path):
                    prompt_file = os.path.join(cat_prompt_path, name_no_ext + '.json')
                    if os.path.isfile(prompt_file):
                        try:
                            with open(prompt_file, 'r', encoding='utf-8') as f:
                                prompt_data = json.load(f)
                        except Exception:
                            pass

                item_key = f"{campaign}/{category_folder}/{name_no_ext}"
                fb = data[campaign]['feedback'].get(item_key, {})

                prompt_ratio = prompt_data.get('api_parameters', {}).get('aspect_ratio', '?') if prompt_data else '?'
                bd = brief_data.get(img_rel, {})

                items.append({
                    'id': item_key,
                    'filename': img_file,
                    'image_path': img_rel,
                    'campaign': campaign,
                    'category': category,
                    'aspect_ratio': folder_ratio if folder_ratio != '?' else (prompt_ratio if prompt_data else bd.get('aspect_ratio', '?')),
                    'prompt': prompt_data.get('prompt', '') if prompt_data else bd.get('prompt', ''),
                    'negative_prompt': prompt_data.get('negative_prompt', '') if prompt_data else bd.get('negative_prompt', ''),
                    'image_input': prompt_data.get('image_input', []) if prompt_data else bd.get('image_input', []),
                    'feedback_status': fb.get('status', ''),
                    'feedback_text': fb.get('feedback', ''),
                    'carousel_group': extract_carousel_group(category, name_no_ext),
                    'ad_copy': bd.get('copy') or ad_copy_data.get(category, None),
                    'drive_url': bd.get('drive_url', ''),
                    'mtime': mtime,
                })

            if items:
                data[campaign]['batches'][category_folder] = items

    return data


HTML = '''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>''' + TITLE + '''</title>
<style>
* { margin: 0; padding: 0; box-sizing: border-box; }
body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; background: #0f0f0f; color: #eee; display: flex; height: 100vh; }

/* Sidebar */
.sidebar { width: 272px; background: #161616; border-right: 1px solid #2a2a2a; overflow-y: auto; flex-shrink: 0; padding: 20px 16px 40px; position: relative; }
.sidebar-brand { font-size: 18px; font-weight: 700; color: #fff; letter-spacing: 0.3px; margin-bottom: 24px; padding-bottom: 16px; border-bottom: 1px solid #2a2a2a; }
.sidebar-credit { position: absolute; bottom: 12px; left: 16px; right: 16px; font-size: 11px; color: #444; }
.sidebar-credit a { color: #555; text-decoration: none; transition: color 0.15s; }
.sidebar-credit a:hover { color: #888; }
.sidebar h2 { font-size: 11px; font-weight: 600; color: #555; text-transform: uppercase; letter-spacing: 0.8px; margin: 20px 0 8px; padding-top: 16px; border-top: 1px solid #222; }
.sidebar h2:first-of-type { border-top: none; padding-top: 0; margin-top: 0; }
.nav-btn { display: flex; align-items: center; justify-content: space-between; width: 100%; text-align: left; padding: 7px 12px; border: none; border-left: 3px solid transparent; background: none; color: #999; font-size: 13px; cursor: pointer; border-radius: 0 6px 6px 0; margin-bottom: 1px; transition: all 0.12s; }
.nav-btn:hover { background: #1e1e1e; color: #ccc; }
.nav-btn.active { border-left-color: #2563eb; background: #1a1f2e; color: #fff; font-weight: 600; }
.nav-badge { background: #2a2a2a; color: #888; font-size: 11px; font-weight: 500; padding: 2px 8px; border-radius: 10px; flex-shrink: 0; }
.nav-btn.active .nav-badge { background: #1e3a5f; color: #60a5fa; }

/* Stats */
.stats { margin-top: 20px; padding: 14px; background: #1a1a1a; border-radius: 10px; border: 1px solid #222; }
.stats-title { font-size: 11px; font-weight: 600; color: #555; text-transform: uppercase; letter-spacing: 0.5px; margin-bottom: 10px; }
.stats-row { display: flex; flex-wrap: wrap; gap: 6px; }
.stat-pill { font-size: 11px; font-weight: 500; padding: 4px 10px; border-radius: 8px; }
.stat-pill.total { background: #222; color: #aaa; }
.stat-pill.approved { background: #1a4d2e; color: #4ade80; }
.stat-pill.rejected { background: #4d1a1a; color: #f87171; }
.stat-pill.needs_revision { background: #4d3a1a; color: #fbbf24; }
.stat-pill.pending { background: #1a1a3d; color: #818cf8; }

/* Main grid */
.main { flex: 1; overflow-y: auto; padding: 24px; }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 16px; }
.card { background: #181818; border: 1px solid #222; border-radius: 12px; overflow: hidden; cursor: pointer; transition: transform 0.15s, box-shadow 0.15s, border-color 0.15s; position: relative; }
.card:hover { transform: translateY(-3px); box-shadow: 0 12px 32px rgba(0,0,0,0.5); border-color: #333; }
.card-img { position: relative; aspect-ratio: 1/1; overflow: hidden; }
.card-img img, .card-img .carousel-slide { width: 100%; height: 100%; display: block; object-fit: cover; object-position: center; }
.card-info { padding: 10px 14px; border-top: 1px solid #222; }
.card-info .name { font-size: 14px; font-weight: 600; color: #ddd; }
.card-info .meta { font-size: 12px; color: #666; margin-top: 3px; }
.card-status { position: absolute; top: 10px; right: 10px; font-size: 11px; font-weight: 600; padding: 4px 10px; border-radius: 6px; backdrop-filter: blur(8px); z-index: 2; }
.card-status.approved { background: rgba(26,77,46,0.9); color: #4ade80; }
.card-status.rejected { background: rgba(77,26,26,0.9); color: #f87171; }
.card-status.needs_revision { background: rgba(77,58,26,0.9); color: #fbbf24; }
.card-cat-dot { display: inline-block; width: 7px; height: 7px; border-radius: 50%; margin-right: 6px; vertical-align: middle; }
.card-campaign-label { font-size: 11px; color: #555; margin-top: 2px; }
.copy-name-btn { background: none; border: 1px solid #333; color: #555; font-size: 10px; padding: 1px 6px; border-radius: 4px; cursor: pointer; margin-left: 6px; transition: all 0.12s; vertical-align: middle; }
.copy-name-btn:hover { color: #aaa; border-color: #555; }
.copy-name-btn.copied { color: #4ade80; border-color: #4ade80; }
.modal-name-row { display: flex; align-items: center; gap: 8px; }
.modal-name-row h2 { margin: 0; }
.modal-copy-name { background: none; border: 1px solid #333; color: #666; font-size: 11px; padding: 3px 8px; border-radius: 4px; cursor: pointer; transition: all 0.12s; }
.modal-copy-name:hover { color: #aaa; border-color: #555; }
.modal-copy-name.copied { color: #4ade80; border-color: #4ade80; }
.card-drive-link { position: absolute; bottom: 46px; right: 10px; background: rgba(0,0,0,0.7); backdrop-filter: blur(8px); border: 1px solid #333; color: #aaa; font-size: 11px; font-weight: 500; padding: 4px 8px; border-radius: 6px; text-decoration: none; z-index: 2; transition: all 0.12s; }
.card-drive-link:hover { color: #fff; border-color: #555; background: rgba(0,0,0,0.9); }
.modal-drive-btns { display: flex; gap: 8px; margin-bottom: 16px; }
.drive-btn { padding: 8px 14px; background: #1a2332; border: 1px solid #2563eb; color: #60a5fa; border-radius: 8px; font-size: 12px; font-weight: 600; text-decoration: none; cursor: pointer; transition: all 0.12s; }
.drive-btn:hover { background: #1e3a5f; color: #93c5fd; }
.drive-copy-btn { padding: 8px 14px; background: none; border: 1px solid #333; color: #888; border-radius: 8px; font-size: 12px; cursor: pointer; transition: all 0.12s; }
.drive-copy-btn:hover { color: #ccc; border-color: #555; }
.drive-copy-btn.copied { color: #4ade80; border-color: #4ade80; }

/* Modal */
.modal-overlay { display: none; position: fixed; top: 0; left: 0; right: 0; bottom: 0; background: rgba(0,0,0,0.88); backdrop-filter: blur(4px); z-index: 100; overflow-y: auto; }
.modal-overlay.open { display: flex; }
.modal { display: flex; max-width: 1400px; width: 95%; margin: 24px auto; gap: 24px; }
.modal-img { flex: 1; min-width: 0; display: flex; flex-direction: column; align-items: center; }
.modal-img img { max-height: 80vh; width: auto; max-width: 100%; border-radius: 12px; object-fit: contain; }
.modal-details { width: 420px; flex-shrink: 0; background: #181818; border: 1px solid #2a2a2a; border-radius: 12px; padding: 24px; overflow-y: auto; max-height: 90vh; }
.modal-details h2 { font-size: 18px; font-weight: 700; margin-bottom: 4px; }
.modal-details .meta { color: #888; font-size: 13px; margin-bottom: 16px; }
.modal-details h3 { font-size: 11px; font-weight: 600; color: #555; text-transform: uppercase; letter-spacing: 0.5px; margin: 18px 0 6px; }
.modal-details .prompt-text { font-size: 13px; line-height: 1.5; color: #ccc; background: #111; padding: 14px; border-radius: 8px; border: 1px solid #222; white-space: pre-wrap; word-break: break-word; max-height: 200px; overflow-y: auto; }
.modal-details .ref-urls { font-size: 12px; color: #888; }
.modal-details .ref-urls a { color: #60a5fa; text-decoration: none; }
.modal-details .ref-urls a:hover { text-decoration: underline; }

/* Ad Copy */
.ad-copy-section { background: #111; border: 1px solid #262626; border-radius: 8px; padding: 14px; margin-bottom: 4px; }
.copy-field { margin-bottom: 12px; }
.copy-field:last-child { margin-bottom: 0; }
.copy-field label { font-size: 10px; font-weight: 600; color: #555; text-transform: uppercase; letter-spacing: 0.5px; display: flex; align-items: center; justify-content: space-between; margin-bottom: 4px; }
.copy-text { font-size: 13px; line-height: 1.5; color: #ccc; white-space: pre-wrap; }
.copy-btn-sm { background: none; border: 1px solid #333; color: #666; font-size: 10px; padding: 2px 6px; border-radius: 4px; cursor: pointer; transition: all 0.12s; }
.copy-btn-sm:hover { color: #aaa; border-color: #555; }
.copy-btn-sm.copied { color: #4ade80; border-color: #4ade80; }
.no-copy { font-size: 12px; color: #444; font-style: italic; }

/* Category color dot */
.cat-dot { display: inline-block; width: 8px; height: 8px; border-radius: 50%; margin-right: 8px; flex-shrink: 0; }
.modal-cat-label { font-weight: 600; }

/* Feedback form */
.fb-section { margin-top: 20px; padding-top: 18px; border-top: 1px solid #2a2a2a; }
.fb-btns { display: flex; gap: 8px; margin-bottom: 12px; }
.fb-btn { padding: 10px 16px; border: 1px solid #333; background: none; color: #999; border-radius: 8px; cursor: pointer; font-size: 13px; font-weight: 500; transition: all 0.12s; }
.fb-btn:hover { background: #1e1e1e; color: #ccc; }
.fb-btn.selected.approved { border-color: #4ade80; color: #4ade80; background: #1a4d2e; }
.fb-btn.selected.rejected { border-color: #f87171; color: #f87171; background: #4d1a1a; }
.fb-btn.selected.needs_revision { border-color: #fbbf24; color: #fbbf24; background: #4d3a1a; }
.fb-textarea { width: 100%; background: #111; border: 1px solid #2a2a2a; color: #eee; border-radius: 8px; padding: 12px; font-size: 13px; resize: vertical; min-height: 80px; font-family: inherit; transition: border-color 0.12s; }
.fb-textarea:focus { outline: none; border-color: #2563eb; }
.fb-save { margin-top: 10px; padding: 10px 24px; background: #2563eb; color: #fff; border: none; border-radius: 8px; cursor: pointer; font-size: 13px; font-weight: 600; transition: background 0.12s; }
.fb-save:hover { background: #1d4ed8; }
.fb-saved { color: #4ade80; font-size: 13px; margin-left: 10px; display: none; }
.close-btn { position: fixed; top: 16px; right: 24px; background: rgba(0,0,0,0.5); border: 1px solid #333; color: #888; font-size: 24px; width: 40px; height: 40px; border-radius: 50%; cursor: pointer; z-index: 101; display: flex; align-items: center; justify-content: center; transition: all 0.12s; }
.close-btn:hover { color: #fff; border-color: #555; background: rgba(0,0,0,0.8); }
.copy-btn { position: absolute; top: 12px; right: 12px; padding: 8px 14px; background: rgba(0,0,0,0.7); border: 1px solid #444; color: #ddd; border-radius: 8px; cursor: pointer; font-size: 13px; backdrop-filter: blur(8px); transition: all 0.15s; }
.copy-btn:hover { background: rgba(0,0,0,0.9); color: #fff; }
.copy-btn.copied { background: #1a4d2e; border-color: #4ade80; color: #4ade80; }

/* Carousel cards */
.carousel-slides { position: relative; overflow: hidden; }
.carousel-slide { display: none; width: 100%; }
.carousel-slide.active { display: block; }
.carousel-nav { position: absolute; bottom: 0; left: 0; right: 0; display: flex; align-items: center; justify-content: center; gap: 6px; padding: 10px; background: linear-gradient(transparent, rgba(0,0,0,0.7)); z-index: 2; }
.carousel-arrow { background: none; border: 1px solid #333; color: #888; width: 28px; height: 28px; border-radius: 6px; cursor: pointer; font-size: 16px; display: flex; align-items: center; justify-content: center; transition: all 0.12s; }
.carousel-arrow:hover { color: #fff; border-color: #555; background: #222; }
.carousel-dots { display: flex; gap: 5px; align-items: center; }
.carousel-dot { width: 7px; height: 7px; border-radius: 50%; background: #333; transition: background 0.15s; }
.carousel-dot.active { background: #2563eb; }
.carousel-badge { position: absolute; bottom: 10px; right: 10px; background: rgba(0,0,0,0.75); backdrop-filter: blur(8px); color: #aaa; font-size: 10px; font-weight: 600; padding: 3px 8px; border-radius: 4px; }

/* Carousel modal */
.modal-carousel-strip { display: flex; gap: 12px; overflow-x: auto; padding-bottom: 8px; }
.modal-carousel-strip img { height: auto; border-radius: 10px; border: 2px solid transparent; cursor: pointer; transition: border-color 0.12s, opacity 0.12s; opacity: 0.6; flex-shrink: 0; }
.modal-carousel-strip img.active { border-color: #2563eb; opacity: 1; }
.modal-carousel-strip img:hover { opacity: 0.9; }

/* View toggle */
.view-bar { display: flex; align-items: center; justify-content: space-between; margin-bottom: 16px; }
.view-toggle { display: flex; gap: 4px; }
.view-toggle-btn { background: none; border: 1px solid #333; color: #666; width: 32px; height: 32px; border-radius: 6px; cursor: pointer; font-size: 16px; display: flex; align-items: center; justify-content: center; transition: all 0.12s; }
.view-toggle-btn:hover { color: #aaa; border-color: #555; }
.view-toggle-btn.active { color: #fff; border-color: #2563eb; background: #1a1f2e; }
.view-title { font-size: 14px; color: #666; font-weight: 500; }

/* List view */
.list-view { display: flex; flex-direction: column; gap: 2px; }
.list-row { display: flex; align-items: center; gap: 14px; background: #181818; border: 1px solid #222; border-radius: 8px; padding: 8px 14px; cursor: pointer; transition: background 0.12s, border-color 0.12s; }
.list-row:hover { background: #1e1e1e; border-color: #333; }
.list-thumb { width: 52px; height: 52px; border-radius: 6px; object-fit: cover; flex-shrink: 0; }
.list-info { flex: 1; min-width: 0; }
.list-name { font-size: 13px; font-weight: 600; color: #ddd; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.list-meta { font-size: 11px; color: #666; margin-top: 2px; }
.list-actions { display: flex; align-items: center; gap: 8px; flex-shrink: 0; }
.list-status { font-size: 10px; font-weight: 600; padding: 3px 8px; border-radius: 4px; }
.list-status.approved { background: rgba(26,77,46,0.9); color: #4ade80; }
.list-status.rejected { background: rgba(77,26,26,0.9); color: #f87171; }
.list-status.needs_revision { background: rgba(77,58,26,0.9); color: #fbbf24; }
.list-drive { font-size: 11px; color: #60a5fa; text-decoration: none; padding: 3px 8px; border: 1px solid #2563eb33; border-radius: 4px; }
.list-drive:hover { border-color: #2563eb; }

@media (max-width: 900px) {
  .modal { flex-direction: column; }
  .modal-details { width: 100%; max-height: none; }
  .fb-save { width: 100%; }
}
</style>
</head>
<body>

<div class="sidebar">
  <div class="sidebar-brand">''' + TITLE + '''</div>
  <button class="nav-btn" id="latest-btn" onclick="selectLatest()" style="margin-bottom:12px;border-left-color:#f59e0b;color:#f59e0b;font-weight:600;">Latest</button>
  <h2>Campaigns</h2>
  <div id="campaign-list"></div>
  <h2>Categories</h2>
  <div id="category-list"></div>
  <h2>Aspect Ratio</h2>
  <div id="ratio-list"></div>
  <div class="stats" id="stats"></div>
  <div class="sidebar-credit">Built by <a href="https://adamsportfolio.digital" target="_blank">Adam Larson</a></div>
</div>

<div class="main">
  <div class="view-bar">
    <div class="view-title" id="view-title"></div>
    <div class="view-toggle">
      <button class="view-toggle-btn active" id="btn-grid" onclick="setViewMode('grid')" title="Grid view">&#9638;</button>
      <button class="view-toggle-btn" id="btn-list" onclick="setViewMode('list')" title="List view">&#9776;</button>
    </div>
  </div>
  <div class="grid" id="grid"></div>
</div>

<div class="modal-overlay" id="modal">
  <button class="close-btn" onclick="closeModal()">&times;</button>
  <div class="modal">
    <div class="modal-img" style="position:relative;">
        <img id="modal-img" src="" />
        <div class="modal-carousel-strip" id="modal-carousel-strip" style="display:none;"></div>
        <button class="copy-btn" onclick="copyImage()">Copy Image</button>
    </div>
    <div class="modal-details">
      <div class="modal-name-row"><h2 id="modal-name"></h2><button class="modal-copy-name" onclick="copyModalName(this)">copy</button></div>
      <div class="meta" id="modal-meta"></div>
      <div class="modal-drive-btns" id="modal-drive-btns" style="display:none;">
        <a class="drive-btn" id="modal-drive-link" href="" target="_blank">Open in Drive</a>
        <button class="drive-copy-btn" id="modal-drive-copy" onclick="copyDriveLink()">Copy Link</button>
      </div>
      <h3>Ad Copy</h3>
      <div id="modal-adcopy"></div>
      <h3>Prompt</h3>
      <div class="prompt-text" id="modal-prompt"></div>
      <h3>Negative Prompt</h3>
      <div class="prompt-text" id="modal-neg"></div>
      <h3>Reference Images</h3>
      <div class="ref-urls" id="modal-refs"></div>
      <div class="fb-section">
        <h3>Feedback</h3>
        <div class="fb-btns">
          <button class="fb-btn approved" onclick="setStatus('approved')">Approved</button>
          <button class="fb-btn needs_revision" onclick="setStatus('needs_revision')">Needs Revision</button>
          <button class="fb-btn rejected" onclick="setStatus('rejected')">Rejected</button>
        </div>
        <textarea class="fb-textarea" id="fb-text" placeholder="Write feedback here..."></textarea>
        <br>
        <button class="fb-save" onclick="saveFeedback()">Save Feedback</button>
        <span class="fb-saved" id="fb-saved">Saved!</span>
      </div>
    </div>
  </div>
</div>

<script>
let DATA = {};
let currentCampaign = '__all__';
let currentCategory = null;
let currentRatio = null;
let currentItem = null;
let currentCarouselSlides = null;
let viewMode = 'grid';
let isLatest = false;

const CATEGORY_COLORS = {
  'UGC Clean': '#22c55e',
  'Editorial': '#a855f7',
  'DM Conversation': '#3b82f6',
  'Comparison': '#f97316',
  'Social Proof': '#06b6d4',
  'Branded Product': '#f59e0b',
  'Offer': '#ec4899',
  'Holiday Offer': '#ef4444',
};

function catColor(cat) { return CATEGORY_COLORS[cat] || '#888'; }
function catBg(cat, alpha) { const c = catColor(cat); const m = c.match(/^#(..)(..)(..)$/); if (!m) return 'rgba(136,136,136,'+alpha+')'; return `rgba(${parseInt(m[1],16)},${parseInt(m[2],16)},${parseInt(m[3],16)},${alpha})`; }

function renderAdCopy(adCopy) {
  if (!adCopy) return '<div class="no-copy">No ad copy yet</div>';
  const fields = [
    ['Primary Text', adCopy.primary_text],
    ['Headline', adCopy.headline],
    ['Description', adCopy.description],
  ].filter(([,v]) => v);
  if (fields.length === 0) return '<div class="no-copy">No ad copy yet</div>';
  return '<div class="ad-copy-section">' + fields.map(([label, text]) =>
    `<div class="copy-field"><label>${label} <button class="copy-btn-sm" onclick="copyText(event, this, '${text.replace(/'/g, "\\'")}')">copy</button></label><div class="copy-text">${text}</div></div>`
  ).join('') + '</div>';
}

const DISPLAY_NAMES = {
  '_brand': 'Brand Creatives',
  '_pre_avatar': 'Pre-Avatar',
  '__all__': 'All Campaigns'
};

function campaignLabel(key) {
  return DISPLAY_NAMES[key] || key.replace(/_/g, ' ').replace(/\\b\\w/g, c => c.toUpperCase());
}

function getAllItems(campaignKey) {
  const campaigns = campaignKey === '__all__' ? Object.keys(DATA) : [campaignKey];
  let items = [];
  for (const c of campaigns) {
    if (!DATA[c]) continue;
    items = items.concat(Object.values(DATA[c].batches).flat());
  }
  return items;
}

/* Group carousel slides by carousel_group into single entries */
function groupItems(items) {
  const groups = {};
  const result = [];
  for (const item of items) {
    if (item.carousel_group) {
      const key = item.campaign + '/' + item.carousel_group;
      if (!groups[key]) {
        groups[key] = { isCarousel: true, slides: [], id: item.id, campaign: item.campaign, category: item.category, aspect_ratio: item.aspect_ratio, carousel_group: item.carousel_group, feedback_status: item.feedback_status, feedback_text: item.feedback_text };
        result.push(groups[key]);
      }
      groups[key].slides.push(item);
    } else {
      result.push({ isCarousel: false, slides: [item], ...item });
    }
  }
  return result;
}

async function init() {
  const resp = await fetch('/api/data');
  DATA = await resp.json();
  renderCampaigns();
  selectCampaign('__all__');
}

function renderCampaigns() {
  const el = document.getElementById('campaign-list');
  const campaigns = Object.keys(DATA);
  const allTotal = campaigns.reduce((sum, c) => sum + Object.values(DATA[c].batches).flat().length, 0);

  let html = `<button class="nav-btn" data-campaign="__all__" onclick="selectCampaign('__all__')">All <span class="nav-badge">${allTotal}</span></button>`;
  html += campaigns.map(c => {
    const total = Object.values(DATA[c].batches).flat().length;
    return `<button class="nav-btn" data-campaign="${c}" onclick="selectCampaign('${c}')">${campaignLabel(c)} <span class="nav-badge">${total}</span></button>`;
  }).join('');
  el.innerHTML = html;
}

function setViewMode(mode) {
  viewMode = mode;
  document.getElementById('btn-grid').classList.toggle('active', mode === 'grid');
  document.getElementById('btn-list').classList.toggle('active', mode === 'list');
  renderGrid();
}

function selectLatest() {
  isLatest = true;
  currentCampaign = '__all__';
  currentCategory = null;
  currentRatio = null;
  document.querySelectorAll('#campaign-list .nav-btn').forEach(b => b.classList.remove('active'));
  document.getElementById('latest-btn').classList.add('active');
  renderCategories();
  renderRatios();
  renderGrid();
}

function selectCampaign(campaign) {
  isLatest = false;
  currentCampaign = campaign;
  currentCategory = null;
  currentRatio = null;
  document.getElementById('latest-btn').classList.remove('active');
  document.querySelectorAll('#campaign-list .nav-btn').forEach(b => b.classList.toggle('active', b.dataset.campaign === campaign));
  renderCategories();
  renderRatios();
  renderGrid();
}

function renderCategories() {
  const el = document.getElementById('category-list');
  const items = getAllItems(currentCampaign);
  const categoryMap = {};
  items.forEach(i => { categoryMap[i.category] = (categoryMap[i.category] || 0) + 1; });
  const categories = Object.keys(categoryMap).sort();

  let html = `<button class="nav-btn active" data-category="" onclick="selectCategory(null)">All <span class="nav-badge">${items.length}</span></button>`;
  html += categories.map(c => `<button class="nav-btn" data-category="${c}" onclick="selectCategory('${c}')"><span class="cat-dot" style="background:${catColor(c)}"></span>${c} <span class="nav-badge">${categoryMap[c]}</span></button>`).join('');
  el.innerHTML = html;
}

function selectCategory(cat) {
  currentCategory = cat;
  document.querySelectorAll('#category-list .nav-btn').forEach(b => b.classList.toggle('active', cat === null ? !b.dataset.category : b.dataset.category === cat));
  renderGrid();
}

function renderRatios() {
  const el = document.getElementById('ratio-list');
  const items = getAllItems(currentCampaign);
  const ratioMap = {};
  items.forEach(i => { ratioMap[i.aspect_ratio] = (ratioMap[i.aspect_ratio] || 0) + 1; });
  const ratios = Object.keys(ratioMap).sort();

  let html = `<button class="nav-btn active" data-ratio="" onclick="selectRatio(null)">All <span class="nav-badge">${items.length}</span></button>`;
  html += ratios.map(r => `<button class="nav-btn" data-ratio="${r}" onclick="selectRatio('${r}')">${r} <span class="nav-badge">${ratioMap[r]}</span></button>`).join('');
  el.innerHTML = html;
}

function selectRatio(ratio) {
  currentRatio = ratio;
  document.querySelectorAll('#ratio-list .nav-btn').forEach(b => b.classList.toggle('active', ratio === null ? !b.dataset.ratio : b.dataset.ratio === ratio));
  renderGrid();
}

function getItems() {
  let items = getAllItems(currentCampaign);
  if (currentCategory) {
    items = items.filter(i => i.category === currentCategory);
  }
  if (currentRatio) {
    items = items.filter(i => i.aspect_ratio === currentRatio);
  }
  if (isLatest) {
    items.sort((a, b) => (b.mtime || 0) - (a.mtime || 0));
    items = items.slice(0, 40);
  }
  return items;
}

function renderCard(entry, isAll) {
  if (entry.isCarousel && entry.slides.length > 1) {
    const s = entry.slides;
    const gid = entry.campaign + '_' + entry.carousel_group;
    const statusClass = s[0].feedback_status ? `card-status ${s[0].feedback_status}` : '';
    const statusLabel = s[0].feedback_status ? s[0].feedback_status.replace('_', ' ') : '';
    return `<div class="card" onclick="openCarouselModal('${gid}')">
      <div class="card-img">
        <div class="carousel-slides" id="slides-${gid}">
          ${s.map((sl, i) => `<img src="/images/${sl.image_path}?t=${sl.mtime|0}" loading="lazy" class="carousel-slide${i === 0 ? ' active' : ''}" />`).join('')}
        </div>
        ${s[0].feedback_status ? `<div class="${statusClass}">${statusLabel}</div>` : ''}
        <div class="carousel-badge">${s.length} slides</div>
        <div class="carousel-nav">
          <button class="carousel-arrow" onclick="carouselNav(event,'${gid}',-1)">&lsaquo;</button>
          <div class="carousel-dots">
            ${s.map((_, i) => `<span class="carousel-dot${i === 0 ? ' active' : ''}"></span>`).join('')}
          </div>
          <button class="carousel-arrow" onclick="carouselNav(event,'${gid}',1)">&rsaquo;</button>
        </div>
      </div>
      <div class="card-info">
        <div class="name">${entry.carousel_group} DM Carousel</div>
        <div class="meta"><span class="card-cat-dot" style="background:${catColor(entry.category)}"></span>${entry.category} · ${entry.aspect_ratio} · ${s.length} slides</div>
        ${isAll ? `<div class="card-campaign-label">${campaignLabel(entry.campaign)}</div>` : ''}
      </div>
    </div>`;
  } else {
    const item = entry.slides ? entry.slides[0] : entry;
    const statusClass = item.feedback_status ? `card-status ${item.feedback_status}` : '';
    const statusLabel = item.feedback_status ? item.feedback_status.replace('_', ' ') : '';
    return `<div class="card" onclick="openModal('${item.id}')">
      <div class="card-img">
        <img src="/images/${item.image_path}?t=${item.mtime|0}" loading="lazy" />
        ${item.feedback_status ? `<div class="${statusClass}">${statusLabel}</div>` : ''}
        ${item.drive_url ? `<a class="card-drive-link" href="${item.drive_url}" target="_blank" onclick="event.stopPropagation()">Drive</a>` : ''}
      </div>
      <div class="card-info">
        <div class="name">${item.filename} <button class="copy-name-btn" onclick="copyName(event, this, '${item.filename}')">copy</button></div>
        <div class="meta"><span class="card-cat-dot" style="background:${catColor(item.category)}"></span>${item.category} · ${item.aspect_ratio}</div>
        ${isAll ? `<div class="card-campaign-label">${campaignLabel(item.campaign)}</div>` : ''}
      </div>
    </div>`;
  }
}

function carouselNav(event, gid, dir) {
  event.stopPropagation();
  const container = document.getElementById('slides-' + gid);
  if (!container) return;
  const slides = container.querySelectorAll('.carousel-slide');
  const dots = container.closest('.card').querySelectorAll('.carousel-dot');
  let active = 0;
  slides.forEach((s, i) => { if (s.classList.contains('active')) active = i; });
  let next = active + dir;
  if (next < 0) next = slides.length - 1;
  if (next >= slides.length) next = 0;
  slides.forEach((s, i) => s.classList.toggle('active', i === next));
  dots.forEach((d, i) => d.classList.toggle('active', i === next));
}

function renderListRow(entry, isAll) {
  const item = entry.isCarousel ? entry.slides[0] : (entry.slides ? entry.slides[0] : entry);
  const statusHtml = item.feedback_status ? `<span class="list-status ${item.feedback_status}">${item.feedback_status.replace('_',' ')}</span>` : '';
  const driveHtml = item.drive_url ? `<a class="list-drive" href="${item.drive_url}" target="_blank" onclick="event.stopPropagation()">Drive</a>` : '';
  const label = entry.isCarousel ? `${entry.carousel_group} DM Carousel (${entry.slides.length} slides)` : item.filename;
  const clickFn = entry.isCarousel ? `openCarouselModal('${entry.campaign}_${entry.carousel_group}')` : `openModal('${item.id}')`;
  return `<div class="list-row" onclick="${clickFn}">
    <img class="list-thumb" src="/images/${item.image_path}?t=${item.mtime|0}" loading="lazy" />
    <div class="list-info">
      <div class="list-name">${label} <button class="copy-name-btn" onclick="copyName(event, this, '${item.filename}')">copy</button></div>
      <div class="list-meta"><span class="card-cat-dot" style="background:${catColor(item.category)}"></span>${item.category} · ${item.aspect_ratio}${isAll ? ' · ' + campaignLabel(item.campaign) : ''}</div>
    </div>
    <div class="list-actions">${statusHtml} ${driveHtml}</div>
  </div>`;
}

function renderGrid() {
  const items = getItems();
  const grouped = groupItems(items);
  const isAll = currentCampaign === '__all__';
  const el = document.getElementById('grid');

  // View title
  document.getElementById('view-title').textContent = isLatest ? 'Latest' : '';

  if (viewMode === 'list') {
    el.className = 'list-view';
    el.innerHTML = grouped.map(entry => renderListRow(entry, isAll)).join('');
  } else {
    el.className = 'grid';
    el.innerHTML = grouped.map(entry => renderCard(entry, isAll)).join('');
  }

  // Stats based on raw items count
  const approved = items.filter(i => i.feedback_status === 'approved').length;
  const rejected = items.filter(i => i.feedback_status === 'rejected').length;
  const revision = items.filter(i => i.feedback_status === 'needs_revision').length;
  const pending = items.length - approved - rejected - revision;
  document.getElementById('stats').innerHTML = `
    <div class="stats-title">Overview</div>
    <div class="stats-row">
      <span class="stat-pill total">${items.length} total</span>
      ${approved ? `<span class="stat-pill approved">${approved} approved</span>` : ''}
      ${revision ? `<span class="stat-pill needs_revision">${revision} revision</span>` : ''}
      ${rejected ? `<span class="stat-pill rejected">${rejected} rejected</span>` : ''}
      ${pending ? `<span class="stat-pill pending">${pending} pending</span>` : ''}
    </div>
  `;
}

function findItem(id) {
  for (const campaign of Object.values(DATA)) {
    for (const batch of Object.values(campaign.batches)) {
      const item = batch.find(i => i.id === id);
      if (item) return item;
    }
  }
  return null;
}

function showModalForItem(item) {
  document.getElementById('modal-img').src = `/images/${item.image_path}?t=${item.mtime|0}`;
  document.getElementById('modal-name').textContent = item.filename;
  document.getElementById('modal-meta').innerHTML = `${campaignLabel(item.campaign)} · <span class="modal-cat-label" style="color:${catColor(item.category)}">${item.category}</span> · ${item.aspect_ratio}`;
  const driveBtns = document.getElementById('modal-drive-btns');
  if (item.drive_url) {
    document.getElementById('modal-drive-link').href = item.drive_url;
    driveBtns.style.display = 'flex';
  } else {
    driveBtns.style.display = 'none';
  }
  document.getElementById('modal-adcopy').innerHTML = renderAdCopy(item.ad_copy);
  document.getElementById('modal-prompt').textContent = item.prompt || '(no prompt)';
  document.getElementById('modal-neg').textContent = item.negative_prompt || '(none)';
  document.getElementById('modal-refs').innerHTML = (item.image_input || []).map(u => `<a href="${u}" target="_blank">${u.split('/').pop()}</a>`).join('<br>') || '(none)';
  document.getElementById('fb-text').value = item.feedback_text || '';
  document.querySelectorAll('.fb-btn').forEach(b => b.classList.remove('selected'));
  if (item.feedback_status) {
    document.querySelector(`.fb-btn.${item.feedback_status}`).classList.add('selected');
  }
  selectedStatus = item.feedback_status || '';
}

function openModal(id) {
  currentItem = findItem(id);
  currentCarouselSlides = null;
  if (!currentItem) return;
  showModalForItem(currentItem);
  document.getElementById('modal-carousel-strip').style.display = 'none';
  document.getElementById('fb-saved').style.display = 'none';
  document.getElementById('modal').classList.add('open');
}

function openCarouselModal(gid) {
  // Find all slides for this carousel group
  const [campKey, group] = [gid.substring(0, gid.lastIndexOf('_')), gid.substring(gid.lastIndexOf('_') + 1)];
  const allItems = getAllItems(currentCampaign);
  const slides = allItems.filter(i => i.carousel_group === group && i.campaign === campKey).sort((a, b) => a.filename.localeCompare(b.filename));
  if (slides.length === 0) return;

  currentCarouselSlides = slides;
  currentItem = slides[0];
  showModalForItem(currentItem);

  // Render carousel strip
  const strip = document.getElementById('modal-carousel-strip');
  const slideWidth = slides.length <= 3 ? 'width:32%;' : 'width:24%;';
  strip.innerHTML = slides.map((s, i) =>
    `<img src="/images/${s.image_path}?t=${s.mtime|0}" class="${i === 0 ? 'active' : ''}" style="${slideWidth}" onclick="selectCarouselSlide(${i})" />`
  ).join('');
  strip.style.display = 'flex';

  document.getElementById('modal-name').textContent = `${group} DM Carousel · Slide 1 of ${slides.length}`;
  document.getElementById('fb-saved').style.display = 'none';
  document.getElementById('modal').classList.add('open');
}

function selectCarouselSlide(index) {
  if (!currentCarouselSlides || !currentCarouselSlides[index]) return;
  currentItem = currentCarouselSlides[index];
  showModalForItem(currentItem);
  document.getElementById('modal-name').textContent = `${currentItem.carousel_group} DM Carousel · Slide ${index + 1} of ${currentCarouselSlides.length}`;
  const strip = document.getElementById('modal-carousel-strip');
  strip.querySelectorAll('img').forEach((img, i) => img.classList.toggle('active', i === index));
}

function closeModal() { document.getElementById('modal').classList.remove('open'); }
document.addEventListener('keydown', e => { if (e.key === 'Escape') closeModal(); });

async function copyImage() {
  const btn = document.querySelector('.copy-btn');
  const img = document.getElementById('modal-img');
  try {
    const resp = await fetch(img.src);
    const blob = await resp.blob();
    const pngBlob = await new Promise(resolve => {
      const c = document.createElement('canvas');
      const i = new Image();
      i.onload = () => {
        c.width = i.naturalWidth;
        c.height = i.naturalHeight;
        c.getContext('2d').drawImage(i, 0, 0);
        c.toBlob(resolve, 'image/png');
      };
      i.src = URL.createObjectURL(blob);
    });
    await navigator.clipboard.write([new ClipboardItem({ 'image/png': pngBlob })]);
    btn.textContent = 'Copied!';
    btn.classList.add('copied');
    setTimeout(() => { btn.textContent = 'Copy Image'; btn.classList.remove('copied'); }, 2000);
  } catch (e) {
    btn.textContent = 'Failed';
    setTimeout(() => { btn.textContent = 'Copy Image'; }, 2000);
  }
}

async function copyText(event, btn, text) {
  event.stopPropagation();
  try {
    await navigator.clipboard.writeText(text);
    btn.textContent = 'copied!';
    btn.classList.add('copied');
    setTimeout(() => { btn.textContent = 'copy'; btn.classList.remove('copied'); }, 1500);
  } catch(e) {}
}

async function copyName(event, btn, name) {
  event.stopPropagation();
  try {
    await navigator.clipboard.writeText(name);
    btn.textContent = 'copied!';
    btn.classList.add('copied');
    setTimeout(() => { btn.textContent = 'copy'; btn.classList.remove('copied'); }, 1500);
  } catch(e) {}
}

async function copyModalName(btn) {
  const name = document.getElementById('modal-name').textContent;
  try {
    await navigator.clipboard.writeText(name);
    btn.textContent = 'copied!';
    btn.classList.add('copied');
    setTimeout(() => { btn.textContent = 'copy'; btn.classList.remove('copied'); }, 1500);
  } catch(e) {}
}

async function copyDriveLink() {
  const btn = document.getElementById('modal-drive-copy');
  const link = document.getElementById('modal-drive-link').href;
  try {
    await navigator.clipboard.writeText(link);
    btn.textContent = 'Copied!';
    btn.classList.add('copied');
    setTimeout(() => { btn.textContent = 'Copy Link'; btn.classList.remove('copied'); }, 1500);
  } catch(e) {
    btn.textContent = 'Failed';
    setTimeout(() => { btn.textContent = 'Copy Link'; }, 1500);
  }
}

let selectedStatus = '';
function setStatus(s) {
  selectedStatus = s;
  document.querySelectorAll('.fb-btn').forEach(b => b.classList.remove('selected'));
  document.querySelector(`.fb-btn.${s}`).classList.add('selected');
}

async function saveFeedback() {
  if (!currentItem) return;
  const text = document.getElementById('fb-text').value;
  const status = selectedStatus || currentItem.feedback_status || '';
  await fetch('/api/feedback', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ id: currentItem.id, status, feedback: text })
  });
  currentItem.feedback_status = status;
  currentItem.feedback_text = text;
  const campaign = currentItem.id.split('/')[0];
  if (!DATA[campaign].feedback) DATA[campaign].feedback = {};
  DATA[campaign].feedback[currentItem.id] = { status, feedback: text };
  document.getElementById('fb-saved').style.display = 'inline';
  setTimeout(() => { document.getElementById('fb-saved').style.display = 'none'; }, 2000);
  renderGrid();
}

init();
</script>
</body>
</html>'''


class GalleryHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass  # Suppress default logging

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == '/':
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.end_headers()
            self.wfile.write(HTML.encode('utf-8'))

        elif path == '/api/data':
            data = scan_campaigns()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps(data).encode('utf-8'))

        elif path.startswith('/images/'):
            rel_path = unquote(path[len('/images/'):])
            abs_path = os.path.join(CAMPAIGNS_DIR, rel_path)
            abs_path = os.path.normpath(abs_path)
            if not abs_path.startswith(os.path.normpath(CAMPAIGNS_DIR)):
                self.send_error(403)
                return
            if os.path.isfile(abs_path):
                mime = mimetypes.guess_type(abs_path)[0] or 'application/octet-stream'
                self.send_response(200)
                self.send_header('Content-Type', mime)
                self.send_header('Cache-Control', 'max-age=3600')
                self.end_headers()
                with open(abs_path, 'rb') as f:
                    self.wfile.write(f.read())
            else:
                self.send_error(404)

        else:
            self.send_error(404)

    def do_POST(self):
        if self.path == '/api/feedback':
            length = int(self.headers.get('Content-Length', 0))
            body = json.loads(self.rfile.read(length))
            item_id = body.get('id', '')
            parts = item_id.split('/')
            if len(parts) < 2:
                self.send_error(400)
                return

            campaign = parts[0]
            campaign_dir = os.path.join(CAMPAIGNS_DIR, campaign)
            feedback_file = os.path.join(campaign_dir, 'feedback.json')

            feedback = {}
            if os.path.isfile(feedback_file):
                with open(feedback_file, 'r') as f:
                    feedback = json.load(f)

            feedback[item_id] = {
                'status': body.get('status', ''),
                'feedback': body.get('feedback', ''),
                'timestamp': datetime.now().isoformat()
            }

            with open(feedback_file, 'w') as f:
                json.dump(feedback, f, indent=2, ensure_ascii=False)

            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({'ok': True}).encode('utf-8'))
        else:
            self.send_error(404)


def main():
    global CAMPAIGNS_DIR, BRIEFS_DIR, PORT, TITLE

    parser = argparse.ArgumentParser(
        description='Creative Preview Gallery — zero-dependency local web gallery for ad campaigns.'
    )
    parser.add_argument('campaigns_dir', nargs='?', default=None,
                        help='Path to campaigns directory (default: ../.tmp/campaigns relative to script)')
    parser.add_argument('--briefs', default=None,
                        help='Path to briefs directory (optional, enables brief metadata + drive links)')
    parser.add_argument('--port', type=int, default=8765,
                        help='Port to serve on (default: 8765)')
    parser.add_argument('--title', default=None,
                        help='Gallery title (default: "Creative Gallery")')
    args = parser.parse_args()

    if args.campaigns_dir:
        CAMPAIGNS_DIR = os.path.abspath(args.campaigns_dir)
    if args.briefs:
        BRIEFS_DIR = os.path.abspath(args.briefs)
    elif args.campaigns_dir:
        BRIEFS_DIR = None
    PORT = args.port
    if args.title:
        TITLE = args.title

    data = scan_campaigns()
    total_images = sum(
        len(items)
        for campaign_data in data.values()
        for items in campaign_data['batches'].values()
    )
    total_campaigns = len(data)
    total_categories = sum(len(d['batches']) for d in data.values())

    print(f"{TITLE}")
    print(f"Built by Adam Larson — adamsportfolio.digital")
    print(f"Found: {total_images} images across {total_categories} categories, {total_campaigns} campaigns")
    print(f"Open: http://localhost:{PORT}")
    print(f"Press Ctrl+C to stop\n")

    server = HTTPServer(('127.0.0.1', PORT), GalleryHandler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
        server.server_close()


if __name__ == '__main__':
    main()
