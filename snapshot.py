"""Regenerate the public data from bundled, trusted code in an empty database."""
import json
import tempfile
import server


def main():
    with tempfile.TemporaryDirectory() as tmp:
        server.DB = server.Path(tmp)/'baseline.sqlite3'
        server.MODE = 'trusted'
        server.setup()
        data = server.catalog()
        del data['token']
    for key,p in data['problems'].items():
        print(key, [(r['method'],r['error']) for r in p['runs']])
    page = server.ROOT/'index.html'
    before,rest = page.read_text().split('const snapshot=')
    _,after = rest.split('\n',1)
    payload = json.dumps(data,allow_nan=False).replace('<',r'\u003c')
    page.write_text(before+'const snapshot='+payload+'\n'+after)


if __name__ == '__main__':
    main()
