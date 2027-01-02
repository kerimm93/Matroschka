"""Run from repository root with Wrangler 4, Playwright and Chromium."""
import os
import secrets
import signal
import socket
import subprocess
import threading
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen
from urllib.error import HTTPError

from hierarchy import Handler, ThreadingHTTPServer, shutil, sync_playwright


def exercise(browser, origin, worker, token):
    errors = []
    secret = secrets.token_hex(24)
    a, b = [browser.new_page(service_workers='block') for _ in range(2)]
    for p in (a, b):
        p.set_default_timeout(10000)
        p.on('pageerror', lambda e: errors.append(str(e)))
        p.goto(origin)
        p.wait_for_function('db && document.querySelector("main").children.length')
    a.evaluate(Path('tests/merge.js').read_text())
    print('PASS merge matrix')
    api = worker+'/v1'
    for headers, status in [({'Origin':origin},401),({'Origin':'https://example.invalid'},403)]:
        try:
            urlopen(Request(api, headers=headers))
            assert False
        except HTTPError as exc:
            assert exc.code == status

    def start(p, password=secret, auth=token, test=False):
        if not p.is_visible('#syncDialog'):
            p.click('nav [data-sync]')
        p.fill('#workerUrl',worker)
        p.fill('#apiToken',auth)
        p.fill('#passphrase',password)
        p.click('#testSync' if test else '#startSync')
        p.wait_for_function('!busy || cancelStep!==null')

    def complete(p, success=True):
        assert p.is_visible('#acceptSync'), p.inner_text('#syncDialog')[:300]
        p.click('#acceptSync')
        p.wait_for_function('!busy')
        msg=p.inner_text('#syncNote')
        if success:
            assert msg.startswith('Synchronisiert'),msg
        p.click('#syncClose')
        return msg

    def edit(p, text):
        p.evaluate("s=>{openDoc(state.docs.find(d=>d.title==='A').id);updateText(s)}",text)

    def read(p):
        return p.evaluate("state.docs.find(d=>d.title==='A').text")

    a.evaluate("newDoc({title:'A',text:'Probe privat\\nMitte\\nEnde'})")
    start(a,auth='invalid',test=True)
    assert 'abgelehnt' in a.inner_text('#syncNote')
    start(a)
    complete(a)
    headers={'Origin':origin,'Authorization':'Bearer '+token}
    data=urlopen(Request(api,headers=headers)).read()
    assert data[:3]==b'MW\x01', (len(data),data[:3])
    assert b'Probe privat' not in data and secret.encode() not in data
    start(b,password='invalid-passphrase-0000')
    assert 'beschädigt' in b.inner_text('#syncNote'), b.inner_text('#syncNote')
    b.evaluate("newDoc({title:'B',text:'Lokal'})")
    start(b)
    assert 'Erstabgleich' in b.inner_text('#syncBody')
    complete(b)
    start(a)
    complete(a)
    assert a.evaluate('state.docs.length') == 2
    print('PASS authentication, ciphertext, separate first inventories')
    edit(a,'Neu\nMitte\nEnde')
    edit(b,'Probe privat\nMitte\nEnde\nAnhang')
    start(a)
    start(b)
    complete(a)
    assert 'inzwischen' in complete(b,False)
    start(b)
    complete(b)
    assert read(b)=='Neu\nMitte\nEnde\nAnhang'
    start(a)
    complete(a)
    edit(a,read(a)+'\nA')
    edit(b,read(b)+'\n<img src=x onerror=alert(1)>')
    start(a)
    complete(a)
    b.set_viewport_size({'width':390,'height':844})
    start(b)
    assert b.is_visible('.diff') and not b.locator('.diff img').count()
    b.click('#syncClose')
    b.wait_for_function('!busy')
    assert read(b).endswith('alert(1)>')
    start(b)
    b.keyboard.press('v')
    b.click('#reviewMerge')
    complete(b)
    assert '\nA\n<img' in read(b)
    print('PASS competing CAS, line merge, mobile diff, escape, cancel, both')
    for after in (False,True):
        edit(b,read(b)+'\n'+str(after))
        def interrupt(route):
            if route.request.method=='PUT':
                if after:
                    assert route.fetch().status==204
                route.abort()
            else:
                route.continue_()
        b.route(api,interrupt)
        start(b)
        assert 'Verbindung' in complete(b,False)
        b.unroute(api,interrupt)
        b.reload()
        b.wait_for_function('db && state.docs.length===2')
        start(b)
        complete(b)
        assert read(b).count(str(after))==1
    # Reload with an outstanding PUT after the worker accepted it.
    edit(b,read(b)+'\nRestart')
    start(b)
    def suspend(route):
        if route.request.method=='PUT':
            assert route.fetch().status==204
            held.append(route)
        else:
            route.continue_()
    held=[]
    b.route(api,suspend)
    b.click('#acceptSync')
    for _ in range(100):
        if held:
            break
        b.wait_for_timeout(100)
    assert held
    b.reload()
    held[0].abort()
    b.unroute(api,suspend)
    b.wait_for_function('db && state.docs.length===2')
    start(a)
    complete(a)
    assert read(a).endswith('Restart')
    edit(a,read(a)+'\nRemote')
    start(a)
    complete(a)
    start(b)
    complete(b)
    assert read(b).endswith('Restart\nRemote')
    print('PASS restart during pending upload, intervening remote revision')
    def corrupt(route):
        response=route.fetch()
        body=bytearray(response.body())
        body[-1]^=1
        route.fulfill(response=response,body=bytes(body))
    b.route(api,corrupt)
    start(b)
    assert 'beschädigt' in b.inner_text('#syncNote'), b.inner_text('#syncNote')
    assert not errors,errors
    print('PASS network interruption before/after commit, restart, tampered ciphertext')


with TemporaryDirectory() as tmp, ThreadingHTTPServer(('127.0.0.1',0),Handler) as web:
    threading.Thread(target=web.serve_forever,daemon=True).start()
    origin=f'http://127.0.0.1:{web.server_port}'
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        port=sock.getsockname()[1]
    worker=f'http://127.0.0.1:{port}'
    token=secrets.token_hex(32)
    path=Path(tmp)
    shutil.copy('backend/worker.mjs',tmp)
    (path/'wrangler.toml').write_text(Path('backend/wrangler.example.toml').read_text().replace(
        'https://card-modus-beta.matroschka.pages.dev',origin))
    (path/'.dev.vars').write_text('TOKEN='+token)
    opts=dict(cwd=tmp,env={**os.environ,'HOME':tmp,'WRANGLER_SEND_METRICS':'false'},
              stdout=subprocess.DEVNULL)
    subprocess.run(['wrangler','d1','execute','DB','--local','--file',str(Path('backend/schema.sql').resolve())],
                   check=True,**opts)
    proc=subprocess.Popen(['wrangler','dev','--local','--ip','127.0.0.1','--port',str(port)],start_new_session=True,**opts)
    try:
        for _ in range(100):
            try:
                urlopen(Request(worker+'/v1',headers={'Origin':origin,'Authorization':'Bearer '+token}))
                break
            except OSError:
                time.sleep(.15)
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=shutil.which('chromium'))
            exercise(browser,origin,worker,token)
            browser.close()
    finally:
        os.killpg(proc.pid,signal.SIGTERM)
        proc.wait(timeout=10)
        web.shutdown()
