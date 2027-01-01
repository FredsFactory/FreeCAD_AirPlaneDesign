"""French voice-over of the demonstration, made with the speech synthesis of macOS (``say``).

    python3 scripts/voiceover.py                       # from ~/Movies/AirPlaneDesign-demo/commentary.fr.srt
    python3 scripts/voiceover.py --voice Jacques --offset 3.2

It writes ``voiceover.fr.m4a`` (and ``.wav``) beside the subtitles, one track the length of the film, to lay under the video in iMovie or
any editor, and ``voiceover.fr.txt``: what is said and when. The times are those of the last run of the demonstration: make the audio
again after filming. ``--offset`` is the time of the film at which the first caption appears.

The sentences of ``NARRATION`` replace the captions, which are too short to be spoken; a caption without a sentence is read as it is.
A sentence too long for its caption is said faster, up to ``--max-rate``, and then pushes the next one."""

import argparse
import os
import re
import subprocess
import sys
import tempfile
import wave

FOLDER = os.path.join(os.path.expanduser("~"), "Movies", "AirPlaneDesign-demo")
FRAMES = 22050  # per second, mono, 16 bits
LEAD, GAP = 0.3, 0.25  # silence after a caption appears, and between two sentences

NARRATION = {
    "AirPlaneDesign : de trois vues à un avion":
        "Avec AirPlaneDesign, partons d'un plan trois vues pour construire un avion.",
    "L'assistant : nom, envergure, profils":
        "Tout commence par l'assistant. On donne un nom à l'avion, son envergure, puis les profils de l'aile et de l'empennage.",
    "Découper la planche trois vues":
        "On charge ensuite la planche trois vues, et l'on encadre chacune des vues : le dessus, le profil et la face. "
        "Chaque vue devient un plan de travail.",
    "Mettre les plans à l'échelle":
        "Les plans sont mis à l'échelle : deux points sur le dessin suffisent, avec la distance réelle qui les sépare.",
    "Les points principaux : nez, aile, stabilisateur, dérive":
        "On repère les points principaux : le nez, l'aile, le stabilisateur et la dérive.",
    "La forme de l'aile, sur la vue de dessus":
        "La forme de l'aile se relève directement sur la vue de dessus.",
    "Une pause : on ajuste les points sur le contour":
        "La séquence peut être mise en pause, pour ajuster les points.",
    "Le tableau des points : le point choisi est en vert":
        "Le tableau liste tous les points. Celui que l'on choisit s'affiche en vert.",
    "« Reprendre la séquence »":
        "Puis on reprend la séquence.",
    "Puis le dièdre, sur la vue de face":
        "Le dièdre se mesure sur la vue de face.",
    "Stabilisateur et dérive":
        "Viennent ensuite le stabilisateur et la dérive.",
    "Le cône d'hélice : sa pointe et les deux bords de son arrière":
        "Pour le cône d'hélice, trois points suffisent : sa pointe, et les deux bords de son arrière.",
    "Le contour du fuselage : profil, axe et côté":
        "Reste le contour du fuselage : le profil de côté, l'axe, et la largeur vue de dessus.",
    "La génération : un résumé":
        "Un résumé rassemble les valeurs relevées, puis l'avion est généré.",
    "Afficher les deux moitiés de l'aile et du stabilisateur":
        "Affichons les deux moitiés de l'aile et du stabilisateur.",
    "L'avion : aile, empennage, fuselage et cône":
        "Et voici l'avion complet : l'aile, l'empennage, le fuselage et le cône.",
    "Modifier l'aile : le panneau et les poignées 3D":
        "Modifions l'aile.",
    "L'envergure du tronçon":
        "Tout reste modifiable, au clavier dans le panneau, ou à la souris avec les poignées 3D. Changeons l'envergure du tronçon.",
    "La corde au saumon":
        "Puis la corde au saumon. La forme suit immédiatement.",
    "Les nervures : dix par tronçon, en 3 mm":
        "Passons à la structure : dix nervures, de trois millimètres d'épaisseur.",
    "La clé d'aile":
        "On ajoute la clé d'aile.",
    "Le peigne":
        "Puis le peigne, pour positionner les nervures.",
    "Alléger les nervures":
        "Les nervures sont allégées, pour gagner du poids.",
    "Zoom sur une nervure allégée":
        "Regardons une nervure de près.",
    "Alléger le peigne":
        "Le peigne s'allège aussi.",
    "Zoom sur le peigne allégé":
        "Ses évidements suivent son contour.",
    "Les ailerons":
        "Ajoutons les ailerons.",
    "La gouverne de profondeur, sur le stabilisateur":
        "La profondeur, sur le stabilisateur.",
    "La gouverne de direction, sur la dérive":
        "Et la direction, sur la dérive.",
    "Modifier le fuselage : la hauteur d'une section":
        "Passons au fuselage. Chaque section se modifie : ici, sa hauteur. Le fuselage est recalculé autour d'elle.",
    "Couples et lisses":
        "Voici les couples et les lisses.",
    "« Créer un couple » dans le tronçon choisi":
        "Créons un couple dans le tronçon choisi.",
    "Ses poignées vertes le font glisser":
        "Ses poignées vertes permettent de le faire glisser le long du fuselage, jusqu'à la position voulue.",
    "Une trappe (bêta)":
        "On peut aussi découper une trappe. Cette fonction est encore en version bêta.",
    "Une verrière (bêta)":
        "Et poser une verrière, elle aussi en bêta.",
    "AirPlaneDesign 0.8.7 pour FreeCAD":
        "AirPlaneDesign, pour FreeCAD.",
}


def seconds(stamp):
    hours, minutes, rest = stamp.strip().split(":")
    return int(hours) * 3600 + int(minutes) * 60 + float(rest.replace(",", "."))


def clock(value):
    return "%02d:%04.1f" % divmod(value, 60)


def readSubtitles(text):
    """[(start, end, caption)] of a .srt text."""
    cues = []
    for block in re.split(r"\n\s*\n", text.replace("\r\n", "\n").strip()):
        lines = block.strip().split("\n")
        for index, line in enumerate(lines):
            if "-->" in line:
                start, end = line.split("-->")
                cues.append((seconds(start), seconds(end), " ".join(lines[index + 1:]).strip()))
                break
    return cues


def schedule(cues, speak, rate, maxRate, offset=0.0):
    """[(when, sentence, samples, late)]: ``speak(sentence, rate)`` gives the samples; no two sentences overlap."""
    placed, free = [], 0.0
    for start, end, caption in cues:
        sentence = NARRATION.get(caption, caption)
        begin = max(offset + start + LEAD, free)
        room = offset + end - begin
        samples = speak(sentence, rate)
        length = len(samples) / (2.0 * FRAMES)
        if length > room and maxRate > rate:
            faster = maxRate if room <= 0 else min(maxRate, int(rate * length / room) + 5)
            samples = speak(sentence, faster)
            length = len(samples) / (2.0 * FRAMES)
        placed.append((begin, sentence, samples, max(0.0, begin - offset - start - LEAD)))
        free = begin + length + GAP
    return placed


def track(placed):
    """One mono track with every sentence at its time."""
    data = bytearray()
    for begin, _sentence, samples, _late in placed:
        at = 2 * int(begin * FRAMES)
        data.extend(bytes(max(0, at - len(data))))
        data.extend(samples)
    return bytes(data)


def say(voice, folder):
    def speak(sentence, rate):
        path = os.path.join(folder, "sentence.wav")
        subprocess.run(["say", "-v", voice, "-r", str(rate), "-o", path, "--file-format=WAVE",
                        "--data-format=LEI16@%d" % FRAMES, sentence], check=True)
        with wave.open(path) as stream:
            return stream.readframes(stream.getnframes())
    return speak


def main(arguments=None):
    parser = argparse.ArgumentParser(description="French voice-over of the AirPlaneDesign demonstration (macOS).")
    parser.add_argument("subtitles", nargs="?", default=os.path.join(FOLDER, "commentary.fr.srt"))
    parser.add_argument("--voice", default="Thomas", help="a voice of `say -v '?'` (default: Thomas)")
    parser.add_argument("--rate", type=int, default=175, help="words per minute (default: 175)")
    parser.add_argument("--max-rate", type=int, default=215, help="fastest rate for a sentence too long")
    parser.add_argument("--offset", type=float, default=0.0, help="time of the film when the first caption appears")
    options = parser.parse_args(arguments)
    if sys.platform != "darwin":
        parser.error("this script needs the `say` command of macOS")
    with open(options.subtitles, encoding="utf-8") as stream:
        cues = readSubtitles(stream.read())
    with tempfile.TemporaryDirectory() as folder:
        placed = schedule(cues, say(options.voice, folder), options.rate, options.max_rate, options.offset)
    base = os.path.join(os.path.dirname(os.path.abspath(options.subtitles)), "voiceover.fr")
    with wave.open(base + ".wav", "wb") as stream:
        stream.setnchannels(1)
        stream.setsampwidth(2)
        stream.setframerate(FRAMES)
        stream.writeframes(track(placed))
    subprocess.run(["afconvert", "-f", "m4af", "-d", "aac", base + ".wav", base + ".m4a"], check=True)
    with open(base + ".txt", "w", encoding="utf-8") as stream:
        for begin, sentence, _samples, _late in placed:
            stream.write("%s  %s\n" % (clock(begin), sentence))
    late = [(begin, value) for begin, _sentence, _samples, value in placed if value > 1.0]
    for begin, value in late:
        print("late by %.1f s at %s" % (value, clock(begin)))
    print("%d sentences, %d late, %s" % (len(placed), len(late), base + ".m4a"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
