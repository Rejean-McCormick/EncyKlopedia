"""Native, explicitly requested Windows transfer. No mutation of production state.
The endpoint only accepts a known mission or the pinned reference library.
"""
import ctypes,os,struct,time,threading
from pathlib import Path
from .codec import sha,unpack
from .store import meta
from . import library
LIBRARY_PROMPT=('Conserve cette bibliothèque V9 comme contexte de référence commun. Consulte ses ressources selon la mission. Elles ne constituent pas des preuves ; seul le corpus de chaque mission autorise les assertions.\n\n'
    'Convention permanente de livraison SEL/ENR : pour chaque nouvelle mission, lis mission_id dans son manifest.json. Le ZIP de retour doit porter exactement le nom <mission_id>_RETURN.zip (identifiant complet, type SEL ou ENR inclus). Ne réutilise jamais le nom ou l’identifiant d’une mission précédente, même dans la même conversation. Si le fichier entrant a été renommé au téléchargement, le manifeste reste l’autorité. Utilise ce nom pour --out du SDK, vérifie le fichier réellement créé, puis fournis uniquement son lien de téléchargement. Aucun RETURN.zip générique. Cette convention concerne uniquement le transport, pas le contenu ni les exigences de la mission.')
_LOCK=threading.Lock()

def payloads(text,path):
    path=Path(path).resolve(strict=True)
    if not path.is_file() or '\x00' in text or '\x00' in str(path):raise ValueError('Transfert invalide')
    return (text+'\x00').encode('utf-16le'),struct.pack('<IiiII',20,0,0,0,1)+(str(path)+'\x00\x00').encode('utf-16le')

def copy_windows(text,path):
    if os.name!='nt':raise OSError('Presse-papiers natif Windows indisponible')
    from ctypes import wintypes as w
    raw_text,raw_file=payloads(text,path);u=ctypes.WinDLL('user32',use_last_error=True);k=ctypes.WinDLL('kernel32',use_last_error=True)
    def signature(dll,name,args,ret):
        f=getattr(dll,name);f.argtypes=args;f.restype=ret;return f
    create=signature(u,'CreateWindowExW',[w.DWORD,w.LPCWSTR,w.LPCWSTR,w.DWORD,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_int,w.HWND,w.HMENU,w.HINSTANCE,w.LPVOID],w.HWND)
    destroy=signature(u,'DestroyWindow',[w.HWND],w.BOOL)
    open_clip=signature(u,'OpenClipboard',[w.HWND],w.BOOL);empty=signature(u,'EmptyClipboard',[],w.BOOL);setdata=signature(u,'SetClipboardData',[w.UINT,w.HANDLE],w.HANDLE);close=signature(u,'CloseClipboard',[],w.BOOL)
    alloc=signature(k,'GlobalAlloc',[w.UINT,ctypes.c_size_t],w.HGLOBAL);lock=signature(k,'GlobalLock',[w.HGLOBAL],ctypes.c_void_p);unlock=signature(k,'GlobalUnlock',[w.HGLOBAL],w.BOOL);free=signature(k,'GlobalFree',[w.HGLOBAL],w.HGLOBAL)
    def allocate(raw):
        h=alloc(2,len(raw))
        if not h:raise OSError('Allocation presse-papiers impossible')
        ptr=lock(h)
        if not ptr:free(h);raise OSError('Verrouillage presse-papiers impossible')
        ctypes.memmove(ptr,raw,len(raw));unlock(h);return h
    # A real owner HWND is necessary for EmptyClipboard + SetClipboardData.
    with _LOCK:
        hwnd=create(0,'STATIC','EncyKlopedia',0,0,0,0,0,None,None,None,None)
        if not hwnd:raise OSError('Fenêtre propriétaire presse-papiers indisponible')
        handles=[];opened=False
        try:
            handles.append(allocate(raw_text));handles.append(allocate(raw_file))
            for _ in range(7):
                if open_clip(hwnd):opened=True;break
                time.sleep(.07)
            if not opened:raise OSError('Presse-papiers occupé')
            if not empty():raise OSError('Presse-papiers non accessible')
            for i,fmt in enumerate((13,15)):
                if not setdata(fmt,handles[i]):raise OSError('Format presse-papiers refusé : '+str(fmt))
                handles[i]=None # Windows owns the memory after successful publication.
        finally:
            if opened:close()
            for h in handles:
                if h:free(h)
            destroy(hwnd)

def bundle(engine,scope,mission=None,expected_sha256=None):
    if scope=='mission':
        with engine.connection(True) as c:
            row=c.execute('SELECT status FROM missions WHERE id=?',(mission,)).fetchone()
            if not row or row[0] not in ('READY','SENT'):raise ValueError('Mission ouverte requise')
        path=engine.path(mission);raw=engine.pack_bytes(mission);prompt=unpack(raw)['INSTRUCTIONS.md'].decode('utf8')
        # Delivery-only note for already published, immutable packs.
        name=mission+'_RETURN.zip'
        if 'Nom exact du fichier de retour : '+name not in prompt:
            # Earlier packs retain their signed instructions and SDK unchanged.
            # The live transfer explicitly supersedes their generic output name.
            note='Nom exact du fichier de retour : '+name
            prompt=note+'\n\n'+prompt+'\n\nNom de livraison (transport uniquement) : vérifie mission_id dans manifest.json, utilise --out '+name+' dans le SDK et crée réellement ce fichier. Fournis uniquement le lien de téléchargement de '+name+' ; aucun RETURN.zip générique. Cette consigne remplace uniquement le nom de sortie des instructions précédentes, sans modifier les exigences de la mission.\n'
    elif scope=='library' and mission is None:
        # Pin current verified bytes and their content-addressed physical file.
        with engine.connection(True) as c:h=meta(c,'library_hash')
        path=engine.root/'library'/(h+'.zip') if h else library.ROOT/'bibliotheque_native.zip'
        raw=path.read_bytes()
        if h and sha(raw)!=h:raise ValueError('Bibliothèque altérée')
        library.verify(raw);prompt=LIBRARY_PROMPT
    else:raise ValueError('Périmètre de transfert invalide')
    digest=sha(raw)
    if expected_sha256 is not None and digest!=expected_sha256:raise ValueError('Artefact modifié : relire le prompt exact')
    return path,raw,prompt,digest

def transfer(engine,scope,mission=None,expected_sha256=None):
    path,raw,prompt,digest=bundle(engine,scope,mission,expected_sha256)
    try:copy_windows(prompt,path)
    except (OSError,ValueError,RuntimeError) as e:return {'ok':False,'mode':'FALLBACK','reason':str(e),'sha256':digest,'bytes':len(raw),'prompt':prompt}
    return {'ok':True,'mode':'CF_UNICODETEXT_AND_CF_HDROP','sha256':digest,'bytes':len(raw),'prompt':prompt}
