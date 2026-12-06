import contextlib
import hashlib
import io
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend_service import Service, friendly_error, make_job, tool_path
from media_pipeline import PremierePP, probe, HIDDEN
import yt_dlp


class BackendTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="Luma teste ação ")
        self.root = Path(self.temp.name).resolve()
        with contextlib.redirect_stdout(io.StringIO()):
            self.service = Service(self.root / "settings.json")
        self.events = []
        self.service.emit = lambda event, **data: self.events.append((event, data))
        self.service.settings['automatic'] = False

    def tearDown(self):
        self.temp.cleanup()

    def test_folder_persistence_cancel_and_rejection(self):
        path = str(self.root / "Vídeos com espaços")
        self.service.command(dict(command="setFolder", kind="video", path=path))
        self.assertEqual(json.loads(self.service.settings_path.read_text(encoding="utf8"))["videoFolder"], path)
        self.service.command(dict(command="setFolder", kind="video", path=None))
        self.assertEqual(self.service.settings["videoFolder"], path)
        with patch('backend_service.writable_folder', side_effect=PermissionError("access denied")):
            self.service.command(dict(command="setFolder", kind="video", path="C:/blocked"))
        self.assertEqual(self.service.settings["videoFolder"], path)
        self.assertEqual(self.events[-1][0], 'error')

    def test_error_redaction_and_auth_opt_in(self):
        secret = 'Cookie: secret-token https://secret.invalid/?signature=secret-token'
        self.assertNotIn('secret-token', friendly_error(Exception(secret)))
        self.assertNotIn('cookiesfrombrowser', self.service.common_options())
        self.assertEqual(self.service.common_options('firefox')['cookiesfrombrowser'], ('firefox',))
        self.assertNotIn('cookiesfrombrowser', self.service.common_options('arbitrary'))

    def test_inspect_requires_explicit_session_consent(self):
        for consent in (False, True):
            with patch('backend_service.yt_dlp.YoutubeDL') as downloader:
                downloader.return_value.__enter__.return_value.extract_info.return_value = {'id':'test','title':'Test'}
                self.service.inspect({'url':'https://www.youtube.com/watch?v=test','mode':'Vídeo','quality':'720p',
                                      'browser':'firefox','sessionConsent':consent})
                self.assertEqual('cookiesfrombrowser' in downloader.call_args.args[0], consent)
            self.assertNotIn('browser', self.service.queue[-1])
            self.assertNotIn('sessionConsent', self.service.queue[-1])

    def test_corrupt_settings_recovery(self):
        self.service.settings_path.write_text('[]',encoding='utf8')
        with contextlib.redirect_stdout(io.StringIO()):
            service=Service(self.service.settings_path)
        self.assertIn('videoFolder',service.settings)

    def test_resolution_cap_has_no_unbounded_fallback(self):
        job = make_job('', 'video', '', '', '', str(self.root), 'Vídeo', '720p')
        options = self.service.options(job)
        formats = [dict(format_id=str(h), url=f'https://example.invalid/{h}.mp4',
                        ext='mp4', height=h, width=h*16//9, vcodec='avc1', acodec='none') for h in (480,720,1080)]
        formats.append(dict(format_id='audio',url='https://example.invalid/audio.m4a',ext='m4a',vcodec='none',acodec='mp4a'))
        with yt_dlp.YoutubeDL(options) as downloader:
            selected=downloader.process_ie_result(dict(id='test',title='Test',formats=formats),download=False)
        self.assertEqual(selected['requested_formats'][0]['height'],720)
        with yt_dlp.YoutubeDL(options) as downloader:
            with self.assertRaises(yt_dlp.utils.ExtractorError):
                downloader.process_ie_result(dict(id='test',title='Test',extractor='fixture',formats=[formats[2],formats[3]]),download=False)

    def test_failed_job_can_restart(self):
        job = make_job('', 'video', '', '', '', str(self.root), 'Vídeo', '720p')
        job['status'] = 'Falhou'
        self.service.queue.append(job)
        with patch.object(self.service, 'start_queue') as start:
            self.service.command({'command': 'retry', 'id': job['id']})
        self.assertEqual(job['status'], 'Na fila')
        start.assert_called_once()

    def test_removed_pending_job_is_not_downloaded(self):
        job = make_job('', 'video', '', '', '', str(self.root), 'Vídeo', '720p')
        self.service.queue.append(job)
        reserved = [job]
        self.service.command({'command':'remove','id':job['id']})
        with patch('backend_service.yt_dlp.YoutubeDL') as downloader:
            self.service.download(reserved)
            downloader.assert_not_called()


@unittest.skipUnless(tool_path('ffmpeg'), 'FFmpeg is required')
class MediaTests(unittest.TestCase):
    def test_copy_and_selective_conversion(self):
        ffmpeg, ffprobe = tool_path('ffmpeg'), tool_path('ffprobe')
        with tempfile.TemporaryDirectory(prefix='Luma ação ') as temp:
            for video, audio in [('libx264','aac'), ('libx264','libopus'), ('libvpx-vp9','aac'), ('libvpx-vp9','libopus')]:
                source = Path(temp) / f'{video}-{audio}.mkv'
                subprocess.run([ffmpeg, '-v','error','-y','-f','lavfi','-i','testsrc2=size=320x180:rate=30000/1001',
                                '-f','lavfi','-i','sine=frequency=440','-t','1','-c:v',video,'-pix_fmt','yuv420p',
                                '-c:a',audio,str(source)], check=True, creationflags=HIDDEN)
                original = probe(source, ffprobe)
                def stream_hash(file, stream):
                    return subprocess.check_output([ffmpeg,'-v','error','-i',str(file),'-map',stream,'-c','copy',
                                                   '-f','hash','-hash','sha256','-'], creationflags=HIDDEN)
                old_video, old_audio = stream_hash(source,'0:v:0'), stream_hash(source,'0:a:0')
                stages = []
                with yt_dlp.YoutubeDL({'quiet':True}) as ydl:
                    pp = PremierePP(ydl,ffmpeg,ffprobe,lambda stage,pct=None: stages.append(stage),lambda:False)
                    _, info = pp.run({'filepath':str(source),'ext':'mkv'})
                final = probe(info['filepath'], ffprobe)
                v,a = final['streams'][:2]
                self.assertEqual((v['codec_name'],v['pix_fmt'],a['codec_name']),('h264','yuv420p','aac'))
                self.assertEqual((v['width'],v['height'],v['r_frame_rate']),(320,180,'30000/1001'))
                self.assertIn('mp4',final['format']['format_name'])
                if video == 'libx264': self.assertEqual(old_video,stream_hash(info['filepath'],'0:v:0'))
                if audio == 'aac': self.assertEqual(old_audio,stream_hash(info['filepath'],'0:a:0'))
                self.assertIn('Salvando',stages)


if __name__ == '__main__': unittest.main()
