"""Integration tests with synthetic data, isolated Chromium and a temporary origin."""
import json
import shutil
import threading
import subprocess
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def exercise(page, url, worker):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("dialog", lambda dialog: dialog.accept())
    page.set_default_timeout(5000)
    js, wait, key = page.evaluate, page.wait_for_function, page.keyboard.press
    page.goto(url)
    wait("db && navigator.serviceWorker.controller !== null")
    js("caches.open('matroschka-unrelated').then(()=>true)")
    wait("caches.has('matroschka-v050-beta2')")
    shutil.copy('sw.js', worker)
    js("navigator.serviceWorker.getRegistration().then(r=>r.update()).then(()=>true)")
    wait("caches.has('matroschka-v050-beta2').then(found=>!found)")
    assert js("caches.has('matroschka-v050-beta3')") and js("caches.has('matroschka-unrelated')")
    print("PASS worker upgrade and cache isolation")

    legacy = js("""() => {
      const data=blank(); data.version=2;
      for(const [id,parentDocId,siblingOrder] of [
        ['A',null,0],['B',null,1],['Y','A',0],['X',null,1],['Z','X',0],['K','Y',0]
      ]) data.docs.push({id,title:id,text:'Probe',created:now(),updated:now(),parentDocId,
        siblingOrder,branch:id==='X'?'A':'',quote:id==='X'?'Probe':'',parentMark:id==='X'?'M':null,
        review:{due:123,interval:2,last:42,closed:false},focusAt:id==='X'?22:0});
      data.marks=[{id:'M',docId:'A',quote:'Probe',created:now(),start:0,end:5,
        starter:true,chunk:false,dismissed:false,orphan:false,reviewTransferred:true}];
      data.reviewSession={mode:'focus',key:'d:X',keys:['d:X'],results:{},round:1,filter:'all'};
      state=data; return save().then(()=>data)
    }""")
    page.reload()
    wait("db && state.docs.length===6")
    assert js("readDB().then(x=>x.version)") == 3

    def order(parent, ids):
        assert js("id=>orderedChildren(id).map(d=>d.id).join('')", parent) == ids

    def load(data):
        js("data=>importFiles([new File([JSON.stringify(data)],'test.json')])", data)

    order(None, 'AB')
    order('A', 'YX')
    review = js("doc('X').review")
    js("openBoard('X','all')")
    key("Alt+ArrowRight")
    order('Y', 'KX')
    assert js("boardSelected==='X' && doc('Z').parentDocId==='X'")
    page.click('[data-origins]')
    page.wait_for_selector('#treeEdges [stroke-dasharray]', state='attached')
    key('Alt+ArrowLeft')
    order('A', 'YX')
    key('Alt+ArrowUp')
    order('A', 'XY')
    key('Alt+ArrowRight')
    order('A', 'XY')
    key('Alt+ArrowDown')
    js("selectBoardCard('Y')")
    key('Alt+ArrowDown')
    key('Alt+ArrowRight')
    order('X', 'ZY')
    key('Alt+ArrowLeft')
    order('A', 'XY')
    js("selectBoardCard('X')")
    before = js('JSON.stringify(state)')
    for target in ['X', 'Z', 'missing']:
        assert not js("p=>moveSubtree('X',p)", target)
        assert js('JSON.stringify(state)') == before
    page.click('.tree-controls summary')
    page.click('[data-move-tree]')
    page.select_option('#moveTarget', 'B')
    page.click('#moveApply')
    order('B', 'X')
    order('X', 'Z')
    assert js("state.docs.length===6 && boardSelected==='X' && doc('X').parentMark==='M'")
    assert js("doc('X').review") == review
    assert js("""focusItems()[0].key==='d:X' && state.reviewSession.key==='d:X'
        && reviewCandidates('regular','all').some(x=>x.key==='d:X')
        && !reviewEligible(entry('m:M'))""")
    assert 'Quelle: A' in js("mdDoc(doc('X'))") and 'Übergeordnet: B' in js("mdDoc(doc('X'))")
    print("PASS legacy migration, structural and extracted moves, cycles, focus and review")
    page.click('[data-source="M"]')
    wait("currentId==='A' && document.querySelector('#body').selectionEnd===5")
    assert page.locator('#body').evaluate('t=>t.selectionStart') == 0
    assert 'unter B' in page.inner_text('[data-markcard="M"]')
    page.click('[data-markcard="M"] [data-open="X"]')
    key('Control+Enter')
    key('Alt+ArrowLeft')
    order(None, 'ABX')
    key('Alt+ArrowLeft')
    order(None, 'ABX')
    js('()=>persistChain')
    page.context.set_offline(True)
    page.reload()
    wait("db && state.docs.length===6")
    order(None, 'ABX')
    assert js("doc('X').parentMark==='M'")
    page.context.set_offline(False)
    with page.expect_download() as downloaded:
        js("exportData('json')")
    backup = json.loads(downloaded.value.path().read_text())
    js("deleteDocument('X')")
    assert js("reviewEligible(entry('m:M')) && !mark('M').reviewTransferred")
    load(backup)
    order(None, 'ABX')
    assert js("doc('X').quote==='Probe' && state.reviewSession.key==='d:X'")
    before = js('JSON.stringify(state)')
    for invalid in [dict(backup, version=99), dict(backup, docs=[dict(backup['docs'][0], parentDocId='A')]+backup['docs'][1:])]:
        load(invalid)
        assert js('JSON.stringify(state)') == before
    old = dict(legacy, version=1, docs=[
        {k:v for k,v in d.items() if k not in ('parentDocId','siblingOrder')}
        for d in legacy['docs'] if d['id'] in ('A','X')])
    load(old)
    order('A', 'X')
    load(legacy)
    order('A', 'YX')
    js("openBoard('X','all');moveSubtree('X','B');deleteDocument('B')")
    order(None, 'AX')
    assert js("doc('X').parentMark==='M'")
    js("openBoard('X','all');moveSubtree('X','Y');moveSubtree('Y',null);deleteDocument('A')")
    order('Y', 'KX')
    order('X', 'Z')
    js("openDoc('X')")
    assert 'Quelle nicht mehr verfügbar' in page.inner_text('.source-quote')
    assert js("!doc('X').parentMark && doc('X').quote==='Probe'")
    print('PASS source navigation, offline, JSON roundtrip, invalid imports, deletion')
    load([dict(content='Gingko', children=[dict(content='Kind', children=[])])])
    assert js("orderedChildren(boardSelected)[0].text==='Kind'")
    key('Control+ArrowRight')
    wait("boardEditing && document.activeElement.id==='body'")
    assert js("doc(boardSelected).reviewExcluded")
    page.fill('#body', 'Neuer Text')
    snapshot = js('doc(boardSelected).parentDocId')
    key('Alt+ArrowLeft')
    assert js('doc(boardSelected).parentDocId') == snapshot
    key('Control+Enter')
    wait("!boardEditing && document.activeElement.id==='activeCardHead'")
    key('Enter')
    wait("boardEditing")
    key('Shift+Enter')
    wait("view==='editor'")
    assert page.input_value('#body') == 'Neuer Text'
    key('Control+Shift+4')
    wait('modal.open')
    key('Escape')
    key('Control+Shift+Enter')
    wait("!['cards','editor'].includes(view)")
    js("newDoc({title:'Original'})")
    page.fill('#body', 'Passage zum Schreiben')
    page.locator('#body').evaluate('t=>t.setSelectionRange(0,7)')
    key('Control+Shift+2')
    page.click('#markList [data-expand]')
    assert js("doc(currentId).parentDocId===mark(doc(currentId).parentMark).docId")
    page.fill('#body', '[[Original]]')
    js('''() => {
        const d=doc(currentId), src=doc(d.parentDocId);
        setDocumentTitle(src,'Neu');
        openBoard(d.id,'all');
        moveSubtree(d.id,null);
    }''')
    assert js('''() => {
        const d=doc(currentId), m=mark(d.parentMark);
        return m.chunk && d.quote==='Passage' && !reviewEligible(entry('m:'+m.id))
          && resolveWiki(d,'Original').id===m.docId;
    }''')
    page.set_viewport_size({'width':390,'height':844})
    js("openDoc(mark(doc(currentId).parentMark).docId)")
    page.click('#mobileMarksToggle')
    assert page.locator('#markList [data-open]').is_visible()
    assert 'Zweige' in page.inner_text('#markList')
    page.click('#timerToggle')
    assert js('timerEnd>Date.now() && timerDoc===currentId')
    page.click('[data-timer="reset"]')
    assert js('timerEnd===0')
    page.locator('#body').evaluate('t=>{t.focus();t.setSelectionRange(8,11)}')
    key('Control+Shift+3')
    page.check('#markList [data-task-check]')
    assert js("taskState(state.marks.find(m=>m.action))==='done'")
    with page.expect_download() as downloaded:
        js("exportData('chunks-json')")
    assert json.loads(downloaded.value.path().read_text())['chunks'][0]['text']=='Passage'
    assert not errors, errors
    print('PASS Gingko, shortcuts, chunk extraction, wiki rename, mobile sidebar, timer, task, chunk export')


if __name__ == '__main__':
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        for name in ['index.html', 'manifest.webmanifest', 'icon-192.png', 'icon-512.png']:
            shutil.copy(name, tmp)
        worker = Path(tmp, 'sw.js')
        worker.write_bytes(subprocess.check_output(['git', 'show', '1bec76e0bde98ad9caa8cdb65e69524c4bb02c39:sw.js']))
        with ThreadingHTTPServer(('127.0.0.1', 0), partial(Handler, directory=tmp)) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            browser = pw.chromium.launch(executable_path=shutil.which('chromium'))
            try:
                exercise(browser.new_page(), f'http://127.0.0.1:{server.server_port}/', worker)
            finally:
                browser.close()
                server.shutdown()
