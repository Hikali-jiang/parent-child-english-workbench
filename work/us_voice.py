"""Build fixed US English speech. Run from repo root, passing model and voices paths."""
import hashlib, re, sys, subprocess
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

VOICE = 'af_heart'
SPEED = .92
ROOT = Path(__file__).resolve().parents[1]
AUDIO = ROOT / 'page' / 'audio'

def spoken(line):
    s = line.translate(str.maketrans("’‘“”（），。！？—", chr(39)*2+chr(34)*2+"(),.!?,"))
    for a,b in [
        ('(/skrʌb/)',''),('[ˈmjuːkəs]',''),('(Stretch arms wide)',''),('(After washing hands)',''),
        ('(sweet/sour/bitter/salty)',''),('[grandma/daddy/a nice friend]','grandma'),
        ('(but safely)','but safely'),('lip up your chin','lift up your chin. Let'),
        ('Let let me','Let me'),('lt was a nice try','It was a nice try'),('window1','window!'),('claim1','claim'),('CCTV1','C C T V one'),
        ('1 2 3','one, two, three'),('120 mils','one hundred and twenty milliliters'),
        ('1st','first'),('20','twenty'),('10','ten'),('7-day','seven day'),
        ("' t","'t"),("' s","'s"),('in /into','in'),('with my card/cash','with my card'),
        ('open/close','open'),('close/open/alarm','close'),('up/ down','up'),
        ('sponge /liquid soap','sponge'),('raincoat/rain boots','raincoat'),
        ('clothes/new year costume','clothes'),('off /shake off','off'),
        ('soap/shower gel','soap'),("brother/sister's","brother's"),("mommy/daddy's","mommy's"),
        ('monkey around/horse around','monkey around'),('winner/You won','winner'),
        ('thunder/vacuum cleaner','thunder'),('Step back/Move back','Step back'),
        ('five nuts paste/custard paste/ice cream paste/pork paste','five nuts paste'),
        ('Animal head/body/leg','Animal head, body, leg'),('add/subtract','add, subtract'),
        ('big/small','big, small'),('bigger/smaller','bigger, smaller'),
        ('sweet/delicious./ It tastes good.', 'sweet. It tastes good.'),
        ('Cover/put your hands over your ear','Put your hands over your ear'),
        ('Yes, I do. /No, I don\'t.',"Yes, I do. No, I don't.")
    ]:
        s=s.replace(a,b)
    s=re.sub(r'([.?])\s*/\s*',r'\1 ',s)
    s=re.sub(r"\s*/\s*[a-zA-Z]+(?:'s)?",'',s)
    s=re.sub('[🍌🍎🐱🐶~()]',' ',s)
    s=re.sub(r'([.!?,])(?=[A-Za-z])',r'\1 ',s)
    s=re.sub(r'\s+([.!?,])',r'\1',s)
    s=re.sub(r'\d',lambda m:'zero one two three four five six seven eight nine'.split()[int(m[0])],s)
    return ' '.join(s.split()).strip(' ,')

# Avoid spelling the letters of common parent-child sound effects.
SOUNDS = {'mwah':'mwˈɑː','mmm':'mˈʌm','hmm':'hˈʌm','mmm-hmm':'mˈʌm hˈʌm',
          'brrr':'bˈɜːɹ','pppppbbbt':'pɹˈʌp','pbbbbbt':'pɹˈʌp',
          'wheee':'wˈiː','ooooh':'ˈuː','ahh':'ˈɑː','thaaaank':'θˈæːŋk',
          'boop':'bˈuːp','vroom':'vɹˈuːm','choo':'tʃˈuː','moo':'mˈuː'}
SOUND = re.compile(r'\b('+'|'.join(sorted(SOUNDS,key=len,reverse=True))+r')\b',re.I)

def phonemes(text):
    parts=[]
    for bit in SOUND.split(text):
        if not bit: continue
        if bit.lower() in SOUNDS: parts.append(SOUNDS[bit.lower()])
        elif re.search('[a-zA-Z]',bit): parts.append(engine.tokenizer.phonemize(bit,'en-us'))
        else: parts.append(re.sub(r'[^,.!?;:]', ' ',bit))
    return re.sub(r'\s+([,.!?;:])',r'\1',' '.join(parts)).strip()

def filename(line):
    key=f'kokoro-v1.0-int8|{VOICE}|en-us|{SPEED}|{spoken(line)}'
    if SOUND.search(spoken(line)): key += "|sounds-v1"
    return hashlib.sha256(key.encode()).hexdigest()[:24]+'.mp3'

def init(model,voices):
    import onnxruntime as ort
    from kokoro_onnx import Kokoro
    global engine
    opt=ort.SessionOptions()
    opt.intra_op_num_threads=1
    opt.inter_op_num_threads=1
    sess=ort.InferenceSession(model,sess_options=opt,providers=['CPUExecutionProvider'])
    engine=Kokoro.from_session(sess,voices)

def make(line):
    import numpy as np
    target=AUDIO/filename(line)
    if target.exists():return
    text=spoken(line)
    custom=bool(SOUND.search(text))
    wave,sr=engine.create(phonemes(text) if custom else text,voice=VOICE,speed=SPEED,lang='en-us',is_phonemes=custom)
    peak=np.abs(wave).max()
    if not np.isfinite(peak) or peak<.01 or not .15<len(wave)/sr<20: raise ValueError(line)
    wave=np.pad(wave*(.87/peak),(1200,2400)).astype('<f4')
    tmp=target.with_suffix('.tmp')
    subprocess.run(['ffmpeg','-loglevel','error','-y','-f','f32le','-ar',str(sr),'-ac','1','-i','pipe:0','-c:a','libmp3lame','-b:a','48k','-f','mp3',str(tmp)],input=wave.tobytes(),check=True)
    tmp.replace(target)

if __name__=='__main__':
    import build_page as b
    lines={r[4] for r in b.load_corpus()[2]} | {r[2] for r in b.load_fallback()[1]}
    unique={filename(x):x for x in sorted(lines)}
    AUDIO.mkdir(exist_ok=True)
    with ProcessPoolExecutor(int(sys.argv[3]),initializer=init,initargs=tuple(sys.argv[1:3])) as pool:
        for i,_ in enumerate(pool.map(make,unique.values())):
            if i%100==0:print(i,len(unique),flush=True)
