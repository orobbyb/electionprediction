"""Export the built Kansas atlas as a self-contained HTML review copy."""
import argparse
import base64
from pathlib import Path


def build_preview(site_root: Path, output: Path):
    html = (site_root / 'index.html').read_text()
    snapshot = (site_root / 'Kansas_GIS_Snapshot.json').read_text()
    html = html.replace('<script id="evidence"', '<script id="previewSnapshot" type="application/json">' + snapshot.replace('</', '<\\/') + '</script>\n<script id="evidence"', 1)
    html = html.replace('<body>', '<body><div style="padding:10px 24px;background:#eff6ff;color:#1e3a8a;font-size:14px;border-bottom:1px solid #bfdbfe"><strong>Review preview.</strong> These changes are not yet published to the live site. Geographic and policy data retain their original dates.</div>', 1)
    for filename, mime in [('county-summary.csv', 'text/csv'), ('Kansas_Overview.svg', 'image/svg+xml'), ('README.md', 'text/plain')]:
        source = site_root / filename
        if source.exists():
            encoded = base64.b64encode(source.read_bytes()).decode()
            html = html.replace('href="./' + filename + '"', 'href="data:' + mime + ';base64,' + encoded + '" download="' + filename + '"')
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(html)
    print(f'Created self-contained review preview: {output}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--site-root', type=Path, default=Path('public/kansas'))
    parser.add_argument('--output', type=Path, default=Path('preview/Kansas_Atlas_Preview.html'))
    args = parser.parse_args()
    build_preview(args.site_root, args.output)
