"""Exercise the packaged JSON-lines backend with a local HTTP fixture or public URL."""
import argparse
import functools
import http.server
import json
import os
from pathlib import Path
import queue
import subprocess
import tempfile
import threading
import time

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--backend', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--url')
    args = parser.parse_args()
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    backend = Path(args.backend).resolve()
    ffmpeg = backend.parent / 'tools' / 'ffmpeg.exe'
    ffprobe = backend.parent / 'tools' / 'ffprobe.exe'
    profile = output / 'perfil' / 'settings.json'
    profile.parent.mkdir(exist_ok=True)
    reports = []
    events = queue.Queue()
    env = {**os.environ, 'PATH': os.path.join(os.environ['SystemRoot'], 'System32')}
    def start():
        p = subprocess.Popen([str(backend), str(profile)], cwd=output, env=env,
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                             text=True, encoding='utf8', creationflags=subprocess.CREATE_NO_WINDOW)
        def read():
            for line in p.stdout:
                try: events.put(json.loads(line))
                except ValueError: pass
        threading.Thread(target=read, daemon=True).start()
        return p
    def wait(predicate, timeout=180):
        deadline = time.monotonic()+timeout
        while time.monotonic()<deadline:
            try: event = events.get(timeout=1)
            except queue.Empty: continue
            if predicate(event): return event
        raise TimeoutError('Backend did not reach the expected state')
    def send(command, **data):
        process.stdin.write(json.dumps({'command':command, **data},ensure_ascii=False)+'\n')
        process.stdin.flush()
    class QuietHandler(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    server = None
    if not args.url:
        fixture = output/'fixture.webm'
        subprocess.run([str(ffmpeg),'-v','error','-y','-f','lavfi','-i','testsrc2=size=640x360:rate=30000/1001',
                        '-f','lavfi','-i','sine=frequency=440','-t','3','-c:v','libvpx-vp9','-c:a','libopus',str(fixture)],check=True)
        server = http.server.ThreadingHTTPServer(('127.0.0.1',0), functools.partial(QuietHandler,directory=str(output)))
        threading.Thread(target=server.serve_forever,daemon=True).start()
        url = f'http://127.0.0.1:{server.server_port}/fixture.webm'
    else:
        url = args.url
    process = start()
    try:
        wait(lambda e:e['event']=='snapshot')
        for kind in ('video','audio'):
            send('setFolder',kind=kind,path=str(output/f'{kind} ação com espaços'))
            wait(lambda e:e['event']=='settings')
        send('setSetting',key='notifications',value=False)
        wait(lambda e:e['event']=='settings')
        if server:
            send('inspect',url=url.replace('fixture.webm','missing.webm'),mode='Vídeo',quality='720p')
            error = wait(lambda e:e['event']=='error')
            wait(lambda e:e['event']=='queue' and not e.get('inspecting'))
            reports.append({'test':'failure recovery','error':error['message']})
        for mode, quality in [('Vídeo','Melhor qualidade'),('Áudio','MP3'),('Áudio','M4A'),('Áudio','Áudio original')]:
            send('inspect',url=url,mode=mode,quality=quality)
            stages = set()
            def finished(event):
                if event['event']=='error': raise RuntimeError(event['message'])
                if event['event']=='queue':
                    stages.update(j['status'] for j in event.get('queue',[]))
                return event['event']=='completed'
            final = wait(finished,600)
            path = final['path']
            data = json.loads(subprocess.check_output([str(ffprobe),'-v','error','-show_streams','-show_format','-of','json',path]))
            streams = data['streams']
            if mode=='Vídeo':
                assert next(s for s in streams if s['codec_type']=='video')['codec_name']=='h264'
                assert next(s for s in streams if s['codec_type']=='audio')['codec_name']=='aac'
                assert Path(path).suffix=='.mp4'
            elif quality != 'Áudio original':
                assert streams[0]['codec_name']==('mp3' if quality=='MP3' else 'aac')
            else:
                assert any(s['codec_type']=='audio' for s in streams)
            reports.append({'test':mode+' '+quality,'path':path,'stages':sorted(stages),'probe':data})
            wait(lambda e:e['event']=='queue' and not e.get('busy'))
        process.stdin.close(); process.wait(timeout=20)
        process = start()
        snapshot=wait(lambda e:e['event']=='snapshot')
        assert snapshot['settings']['videoFolder']==str(output/'video ação com espaços')
        assert snapshot['settings']['audioFolder']==str(output/'audio ação com espaços')
        reports.append({'test':'preferences survive restart','passed':True})
    finally:
        if process.poll() is None:
            process.stdin.close()
            try: process.wait(timeout=10)
            except subprocess.TimeoutExpired: process.kill(); process.wait()
        if server: server.shutdown(); server.server_close()
        (output/'report.json').write_text(json.dumps(reports,ensure_ascii=False,indent=2),encoding='utf8')
    print(json.dumps({'passed':len(reports),'report':str(output/'report.json')},ensure_ascii=True))


if __name__=='__main__': main()
