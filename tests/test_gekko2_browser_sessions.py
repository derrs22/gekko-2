"""A cookie alone cannot resume: proof, origin, lifetime and revocation all matter."""
from concurrent.futures import ThreadPoolExecutor
from http.cookies import SimpleCookie
import http.client
import json
import threading

import pytest

from gekko2.local_api import PaperWorkspace, make_server
from gekko2.local_pairing import BrowserSessions, LauncherPairing


KEY="fictional-browser-session-owner-key-1234567890"
PROOF="P"*43
ORIGIN="http://127.0.0.1:3002"


def cookie_value(header):
    parsed=SimpleCookie();parsed.load(header)
    return BrowserSessions.COOKIE+"="+parsed[BrowserSessions.COOKIE].value


def test_both_cookie_and_origin_proof_are_required_and_only_hashes_are_retained():
    now=[0.0]
    sessions=BrowserSessions(KEY,clock=lambda:now[0])
    header=sessions.issue(0,PROOF)
    cookie=cookie_value(header)
    assert "HttpOnly" in header and "SameSite=Strict" in header and "Path=/session" in header
    assert "Max-Age" not in header and KEY not in header and PROOF not in header
    assert sessions.resume(cookie,PROOF)=={"accessKey":KEY}
    assert sessions.resume(cookie,"Q"*43) is None  # A different loopback origin cannot read the proof.
    assert sessions.resume("",PROOF) is None
    assert sessions.resume(cookie,None) is None
    assert cookie.split("=",1)[1] not in repr(sessions._tokens)
    assert PROOF not in repr(sessions._tokens) and KEY not in repr(sessions._tokens)
    now[0]=BrowserSessions.LIFETIME-0.01
    assert sessions.resume(cookie,PROOF)
    now[0]=BrowserSessions.LIFETIME
    assert sessions.resume(cookie,PROOF) is None


@pytest.mark.parametrize("proof",[None,True,[],{},"", "x"*42,"x"*44,"é"*43," "*43])
def test_invalid_proofs_never_create_browser_authority(proof):
    sessions=BrowserSessions(KEY)
    with pytest.raises(ValueError): sessions.issue(0,proof)
    assert not sessions._tokens
    assert sessions.resume("gekko2_resume="+"x"*43,proof) is None


def test_sessions_are_bounded_do_not_survive_restart_and_disconnect_invalidates_old_epochs():
    sessions=BrowserSessions(KEY)
    first=cookie_value(sessions.issue(0,PROOF))
    for _ in range(20): latest=cookie_value(sessions.issue(0,PROOF))
    assert len(sessions._tokens)==16 and sessions.resume(first,PROOF) is None
    assert sessions.resume(latest,PROOF)
    assert BrowserSessions(KEY).resume(latest,PROOF) is None
    sessions.end()
    assert sessions.epoch==1 and sessions.resume(latest,PROOF) is None
    for old in (0,True,1.0):
        with pytest.raises(ValueError): sessions.issue(old,PROOF)
    assert sessions.resume(cookie_value(sessions.issue(1,PROOF)),PROOF)


@pytest.fixture
def bridge(tmp_path):
    state=PaperWorkspace(tmp_path/"fictional-browser.db")
    server=make_server(state,KEY,port=0)
    now=[0.0]
    server.browser_sessions=BrowserSessions(KEY,clock=lambda:now[0])
    server.launcher_pairing=LauncherPairing(KEY)
    worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()

    def request(path,body=None,*,method="PUT",key=None,cookie=None,**extra):
        conn=http.client.HTTPConnection("127.0.0.1",server.server_port,timeout=5)
        headers={"Origin":ORIGIN,"Content-Type":"application/json"}
        if key is not None: headers["Authorization"]="Bearer "+key
        if cookie is not None: headers["Cookie"]=cookie
        headers.update(extra)
        conn.request(method,path,body=json.dumps(body) if body is not None else None,headers=headers)
        response=conn.getresponse();raw=response.read()
        result=response.status,json.loads(raw) if raw else None,dict(response.getheaders())
        conn.close();return result
    try: yield state,server,now,request
    finally: server.shutdown();server.server_close();worker.join(5)


def test_http_manual_pair_reload_and_disconnect_do_not_touch_research_or_expose_secrets(bridge):
    state,server,_,request=bridge
    before=state.snapshot()
    status,snapshot,_=request("/workspace",method="GET",key=KEY)
    assert status==200 and snapshot["browserSessionEpoch"]==0
    assert KEY not in json.dumps(snapshot) and PROOF not in json.dumps(snapshot)
    status,_,headers=request("/session/connect",{"epoch":0,"browserProof":PROOF},key=KEY)
    assert status==204 and headers["Access-Control-Allow-Credentials"]=="true"
    cookie=cookie_value(headers["Set-Cookie"])
    assert request("/workspace",method="GET",cookie=cookie)[0]==401
    status,result,headers=request("/session/resume",{"browserProof":PROOF},cookie=cookie)
    assert status==200 and result=={"accessKey":KEY} and "Set-Cookie" not in headers
    assert headers["Cache-Control"]=="no-store"
    assert request("/session/resume",{"browserProof":"Q"*43},cookie=cookie)[0]==204
    assert request("/session/resume",{"browserProof":PROOF})[0]==204
    status,_,headers=request("/session/end",{})
    assert status==204 and "Max-Age=0" in headers["Set-Cookie"]
    assert request("/session/resume",{"browserProof":PROOF},cookie=cookie)[0]==204
    assert request("/session/connect",{"epoch":0,"browserProof":PROOF},key=KEY)[0]==409
    assert request("/session/connect",{"epoch":1,"browserProof":PROOF},key=KEY)[0]==204
    assert state.snapshot()==before


@pytest.mark.parametrize("headers",[{"Origin":"https://hostile.example"},{"Origin":"null"},
    {"Origin":"http://127.0.0.1:3006"},{"Host":"localhost"},{"Host":"hostile.example"}])
def test_untrusted_requests_cannot_create_resume_or_revoke_authority(bridge,headers):
    _,server,_,request=bridge
    cookie=cookie_value(server.browser_sessions.issue(0,PROOF))
    ticket=server.launcher_pairing.ticket
    for path,body in (("/session/connect",{"epoch":0,"browserProof":PROOF}),
                      ("/session/resume",{"browserProof":PROOF}),("/session/end",{}),
                      ("/session/pair",{"ticket":ticket,"browserProof":PROOF})):
        status,payload,received=request(path,body,key=KEY,cookie=cookie,**headers)
        assert status==403 and KEY not in json.dumps(payload) and "Set-Cookie" not in received
    assert server.browser_sessions.epoch==0 and server.browser_sessions.resume(cookie,PROOF)
    assert server.launcher_pairing.ticket==ticket


def test_launcher_pairing_protects_cookie_and_logout_cancels_pending_handoff(bridge):
    _,server,_,request=bridge
    ticket=server.launcher_pairing.ticket
    status,payload,headers=request("/session/pair",{"ticket":ticket,"browserProof":PROOF})
    assert status==200 and payload=={"accessKey":KEY}
    cookie=cookie_value(headers["Set-Cookie"])
    assert request("/session/pair",{"ticket":ticket,"browserProof":PROOF})[0]==401
    assert request("/session/resume",{"browserProof":PROOF},cookie=cookie)[0]==200
    server.launcher_pairing=LauncherPairing(KEY);pending=server.launcher_pairing.ticket
    request("/session/end",{})
    assert request("/session/pair",{"ticket":pending,"browserProof":PROOF})[0]==401
    assert request("/session/resume",{"browserProof":PROOF},cookie=cookie)[0]==204


def test_http_expiry_and_invalid_bearer_are_not_resume_authority(bridge):
    _,server,now,request=bridge
    assert request("/session/connect",{"epoch":0,"browserProof":PROOF},key="invalid")[0]==401
    cookie=cookie_value(server.browser_sessions.issue(0,PROOF))
    now[0]=BrowserSessions.LIFETIME
    assert request("/session/resume",{"browserProof":PROOF},cookie=cookie)[0]==204
    for malformed in (None,[],{"unexpected":True},{"browserProof":PROOF,"extra":True}):
        assert request("/session/end",malformed)[0]==400
    assert server.browser_sessions.epoch==0


def test_status_is_strictly_local_and_reveals_only_managed_fingerprints(bridge):
    _,server,_,request=bridge
    assert request("/session/status",method="GET")[0]==404
    server.dashboard_identity={"application":"gekko2","protocol":1,"databaseHash":"a"*64,"dashboardHash":"b"*64}
    status,payload,_=request("/session/status",method="GET")
    assert status==200 and payload==server.dashboard_identity
    assert KEY not in json.dumps(payload) and PROOF not in json.dumps(payload)
    assert request("/session/status",method="GET",Origin="https://hostile.example")[0]==403
