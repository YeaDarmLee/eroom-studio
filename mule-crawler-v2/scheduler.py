"""6시간마다 mule_login.py 실행. 마지막 성공 시각을 last_run.json에 저장 -> 재부팅/종료 후에도 경과 시간 계산."""
import json, os, socket, subprocess, sys, time
from datetime import datetime, timedelta

BASE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(BASE, "last_run.json")
LOG = os.path.join(BASE, "scheduler.log")
INTERVAL = timedelta(hours=6)
RETRY = timedelta(minutes=30)  # 실패 시 재시도 간격
CHECK_SEC = 60


def log(msg):
    line = f"{datetime.now():%Y-%m-%d %H:%M:%S} {msg}"
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")
    print(line, flush=True)


def load():
    try:
        with open(STATE, encoding="utf-8") as f:
            d = json.load(f)
        return {k: datetime.fromisoformat(v) for k, v in d.items()}
    except Exception:
        return {}


def save(d):
    with open(STATE, "w", encoding="utf-8") as f:
        json.dump({k: v.isoformat() for k, v in d.items()}, f)


def main():
    # 중복 실행 방지 (같은 포트 점유 시 종료)
    lock = socket.socket()
    try:
        lock.bind(("127.0.0.1", 47124))
    except OSError:
        sys.exit("이미 scheduler가 실행 중입니다.")

    # --once: 작업 스케줄러가 6시간마다 깨워서 호출. 실행 후 종료(PC 절전은 bat이 처리)
    once = "--once" in sys.argv
    interval = INTERVAL - timedelta(minutes=30) if once else INTERVAL  # 직전 실행 소요시간만큼 오차 허용
    tries = 0
    log("scheduler 시작" + (" (once)" if once else ""))
    while True:
        st = load()
        now = datetime.now()
        due = now - st.get("success", datetime.min) >= interval
        cooled = now - st.get("attempt", datetime.min) >= RETRY
        if once and (not due or tries >= 3):  # ponytail: 3회 실패하면 포기, 다음 6시간 주기에 재시도
            break
        if due and cooled:
            tries += 1
            log(f"실행 시작 (마지막 성공: {st.get('success', '없음')})")
            st["attempt"] = now
            save(st)
            env = {**os.environ, "PYTHONIOENCODING": "utf-8", "MULE_UNATTENDED": "1"}
            try:  # 직전 실행에서 실패한 지점만 재시도 (성공한 지점 중복 갱신 방지)
                with open(os.path.join(BASE, "failed_branches.txt"), encoding="utf-8") as f:
                    only = f.read().strip()
                if only:
                    env["MULE_TARGET_BRANCHES"] = only
                    log(f"재시도 대상 지점: {only}")
            except OSError:
                pass
            rc = subprocess.run([sys.executable, "mule_login.py"], cwd=BASE, env=env,
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode
            if rc == 0:
                st["success"] = datetime.now()
                save(st)
            log(f"실행 종료 rc={rc}" + ("" if rc == 0 else f" -> {RETRY} 후 재시도"))
        time.sleep(CHECK_SEC)
    log("scheduler 종료 (once)")


if __name__ == "__main__":
    main()
