"""Montagem e renderização local com FFmpeg (Estúdio Viral IA, V3).

Junta as imagens do projeto (na ordem do nome do arquivo) com a narração e, opcionalmente,
uma trilha de fundo, e gera um MP4 H.264/AAC pronto para publicar.
- Short: 1080x1920 (9:16) · Longo: 1920x1080 (16:9) · 30 fps.
- Cada imagem dura (duração da narração ÷ nº de imagens), ou o tempo fixo escolhido.
- Movimento opcional (zoom suave estilo Ken Burns) e transições em fade.
Roda 100% no computador, sem custo e sem internet.
"""
import os
import re
import shutil
import subprocess

IMG_EXT = (".jpg", ".jpeg", ".png", ".webp", ".bmp")
AUD_EXT = (".mp3", ".wav", ".m4a", ".aac", ".ogg", ".opus", ".flac")
VID_EXT = (".mp4", ".mov", ".webm", ".m4v")  # clipes por cena (ex.: Veo no Flow)
MEDIA_EXT = IMG_EXT + VID_EXT


def is_video(path):
    return str(path).lower().endswith(VID_EXT)
SIZES = {"short": (1080, 1920), "longo": (1920, 1080)}
FPS = 30


class MontageError(Exception):
    pass


def ffmpeg():
    return shutil.which("ffmpeg")


def ffprobe():
    return shutil.which("ffprobe")


def duration(path):
    exe = ffprobe()
    if not exe:
        raise MontageError("ffprobe não encontrado.")
    p = subprocess.run([exe, "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", path],
                       capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
    try:
        return float(p.stdout.strip())
    except ValueError:
        raise MontageError(f"Não consegui ler a duração de {os.path.basename(path)}.")


def _segment_filter(i, w, h, dur, motion, fade, video=False):
    frames = max(1, int(round(dur * FPS)))
    if video:
        # clipe de vídeo: preenche o quadro, repete se for mais curto que a cena e corta no tempo da cena
        f = (f"[{i}:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={FPS},"
             f"trim=duration={dur:.3f},setpts=PTS-STARTPTS,setsar=1,format=yuv420p")
    elif motion:
        # zoom suave e centralizado; alterna aproximar/afastar a cada imagem
        z = "min(1+0.12*on/{f},1.12)" if i % 2 == 0 else "max(1.12-0.12*on/{f},1)"
        z = z.format(f=frames)
        f = (f"[{i}:v]scale={w * 2}:{h * 2}:force_original_aspect_ratio=increase,crop={w * 2}:{h * 2},"
             f"zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={w}x{h}:fps={FPS},"
             "setsar=1,format=yuv420p")
    else:
        f = (f"[{i}:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={FPS},"
             f"trim=duration={dur:.3f},setsar=1,format=yuv420p")
    if fade and dur > 1.2:
        f += f",fade=t=in:st=0:d=0.35,fade=t=out:st={dur - 0.35:.3f}:d=0.35"
    return f + f"[v{i}]"


def build_command(images, out, fmt="short", narration=None, music=None, music_volume=0.15,
                  seconds_per_image=4.0, motion=True, fade=True, durations=None, ass_name=None,
                  sfx=None, fonts_dir=None):
    """durations: tempo de cada imagem (storyboard). ass_name: legenda .ass no diretório de trabalho do render.
    images pode ter clipes de vídeo (VID_EXT). sfx: lista de (arquivo, inicio_s, volume) mixados por cima.
    fonts_dir: subpasta (relativa ao diretório do render) com as fontes da legenda."""
    if not images:
        raise MontageError("Escolha pelo menos uma imagem.")
    exe = ffmpeg()
    if not exe:
        raise MontageError("FFmpeg não encontrado neste computador.")
    w, h = SIZES.get(fmt, SIZES["short"])
    if durations:
        if len(durations) != len(images):
            raise MontageError("Cada cena precisa de uma imagem.")
        durs = [max(0.5, float(x)) for x in durations]
        total = sum(durs)
    else:
        total = duration(narration) + 0.6 if narration else len(images) * float(seconds_per_image)
        durs = [total / len(images)] * len(images)
    per = total / len(images)
    if min(durs) < 0.5 or per < 0.8:
        raise MontageError(f"Imagens demais para a duração ({per:.2f} s por imagem). Use menos imagens.")
    cmd = [exe, "-hide_banner", "-y", "-nostdin"]
    for img, dd in zip(images, durs):
        if is_video(img):
            cmd += ["-stream_loop", "-1", "-i", img]
        elif motion:
            cmd += ["-i", img]
        else:
            cmd += ["-loop", "1", "-framerate", str(FPS), "-t", f"{dd:.3f}", "-i", img]
    n = len(images)
    ai = mi = None
    if narration:
        cmd += ["-i", narration]; ai = n
    if music:
        cmd += ["-stream_loop", "-1", "-i", music]; mi = n + (1 if narration else 0)
    sfx = [s for s in (sfx or []) if s and os.path.isfile(s[0])]
    si0 = n + (1 if narration else 0) + (1 if music else 0)
    for s in sfx:
        cmd += ["-i", s[0]]
    parts = [_segment_filter(i, w, h, durs[i], motion, fade, is_video(images[i])) for i in range(n)]
    if ass_name:
        if not re.match(r"^[A-Za-z0-9._-]+\.ass$", ass_name):
            raise MontageError("Nome de legenda inválido.")
        fd = ""
        if fonts_dir:
            if not re.match(r"^[A-Za-z0-9._-]+$", fonts_dir):
                raise MontageError("Pasta de fontes inválida.")
            fd = f":fontsdir={fonts_dir}"
        parts.append("".join(f"[v{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0[vcat]")
        parts.append(f"[vcat]subtitles=filename={ass_name}{fd}[vout]")
    else:
        parts.append("".join(f"[v{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0[vout]")
    amap = None
    if narration and music:
        parts.append(f"[{ai}:a]aresample=48000,apad=pad_dur=0.6[na]")
        parts.append(f"[{mi}:a]aresample=48000,volume={float(music_volume):.3f},"
                     f"afade=t=out:st={max(0, total - 1.5):.3f}:d=1.5[mu]")
        parts.append("[na][mu]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[aout]")
        amap = "[aout]"
    elif narration:
        parts.append(f"[{ai}:a]aresample=48000,apad=pad_dur=0.6[aout]")
        amap = "[aout]"
    elif music:
        parts.append(f"[{mi}:a]aresample=48000,volume={max(float(music_volume), 0.6):.3f},"
                     f"afade=t=out:st={max(0, total - 1.5):.3f}:d=1.5[aout]")
        amap = "[aout]"
    if sfx:
        labels = []
        if amap:
            parts[-1] = parts[-1][: -len("[aout]")] + "[abase]"
            labels.append("[abase]")
        for k, (_, t0, vol) in enumerate(sfx):
            ms = int(max(0.0, float(t0)) * 1000)
            parts.append(f"[{si0 + k}:a]aresample=48000,aformat=channel_layouts=stereo,"
                         f"volume={max(0.0, min(2.0, float(vol))):.2f},adelay={ms}|{ms}[sx{k}]")
            labels.append(f"[sx{k}]")
        parts.append("".join(labels) + f"amix=inputs={len(labels)}:duration=longest:dropout_transition=0:normalize=0,"
                     f"apad,atrim=0:{total:.3f}[aout]")
        amap = "[aout]"
    cmd += ["-filter_complex", ";".join(parts), "-map", "[vout]"]
    if amap:
        cmd += ["-map", amap, "-c:a", "aac", "-b:a", "192k"]
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-r", str(FPS),
            "-t", f"{total:.3f}", "-movflags", "+faststart", "-progress", "pipe:1", "-nostats", out]
    return cmd, total, per, (w, h)


def render(cmd, total, progress=None, timeout=1800, cwd=None):
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8",
                         errors="replace", cwd=cwd, stdin=subprocess.DEVNULL)
    err_tail = []

    def read_err():
        for line in p.stderr:
            err_tail.append(line)
            del err_tail[:-30]
    import threading
    t = threading.Thread(target=read_err, daemon=True)
    t.start()
    try:
        for line in p.stdout:
            m = re.match(r"out_time_us=(\d+)", line.strip())
            if m and progress and total:
                progress(min(99, int(int(m.group(1)) / 1e6 / total * 100)))
        p.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        p.kill()
        raise MontageError("A renderização demorou demais.")
    t.join(timeout=5)
    if p.returncode != 0:
        raise MontageError("O FFmpeg falhou: " + "".join(err_tail)[-600:])
