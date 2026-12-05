import os
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import yt_dlp


class DownloadStoppedError(Exception):
    pass


class YoutubeDownloaderApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("유튜브 대기열 다운로더 v0.1")
        self.root.geometry("620x490")
        self.root.resizable(False, False)

        self.output_dir = os.path.abspath("./downloads")
        self.download_queue = queue.Queue()
        self.is_downloading = False
        self.stop_event = threading.Event()
        self.item_counter = 0
        self.items = {}
        self._setup_ui()

    def _setup_ui(self):
        pad = 20
        tk.Label(self.root, text="유튜브 URL (단일 영상 또는 재생목록):", font=("맑은 고딕", 10, "bold")).pack(anchor="w", padx=pad, pady=(15, 5))
        in_frame = tk.Frame(self.root)
        in_frame.pack(fill="x", padx=pad)

        self.url_entry = tk.Entry(in_frame, font=("맑은 고딕", 10))
        self.url_entry.pack(side="left", fill="x", expand=True, padx=(0, 5))
        self.url_entry.bind("<Return>", lambda e: self.add_single_url())

        tk.Button(in_frame, text="대기열 추가", font=("맑은 고딕", 9, "bold"), bg="#0066cc", fg="white", command=self.add_single_url).pack(side="left", padx=(0, 5))
        tk.Button(in_frame, text="TXT 불러오기", font=("맑은 고딕", 9, "bold"), bg="#2e7d32", fg="white", command=self.load_from_txt).pack(side="right")

        hdr = tk.Frame(self.root)
        hdr.pack(fill="x", padx=pad, pady=(14, 5))
        tk.Label(hdr, text="다운로드 대기열:", font=("맑은 고딕", 10, "bold")).pack(side="left")

        self.stop_btn = tk.Button(hdr, text="전체 중지", font=("맑은 고딕", 8, "bold"), bg="#d32f2f", fg="white", state="disabled", command=self.stop_all_tasks)
        self.stop_btn.pack(side="right", padx=(4, 0))
        self.resume_btn = tk.Button(hdr, text="재개", font=("맑은 고딕", 8, "bold"), bg="#ed6c02", fg="white", state="disabled", command=self.resume_tasks)
        self.resume_btn.pack(side="right", padx=(4, 0))
        tk.Button(hdr, text="전체 비우기", font=("맑은 고딕", 8), command=self.clear_all_items).pack(side="right", padx=(4, 0))
        tk.Button(hdr, text="선택 삭제", font=("맑은 고딕", 8), command=self.delete_selected_items).pack(side="right")

        lst_frame = tk.Frame(self.root)
        lst_frame.pack(fill="both", expand=True, padx=pad)
        sb = tk.Scrollbar(lst_frame)
        sb.pack(side="right", fill="y")

        self.queue_listbox = tk.Listbox(lst_frame, font=("맑은 고딕", 9), yscrollcommand=sb.set, height=9, activestyle="none", selectmode=tk.EXTENDED)
        self.queue_listbox.pack(side="left", fill="both", expand=True)
        sb.config(command=self.queue_listbox.yview)

        fld = tk.Frame(self.root)
        fld.pack(fill="x", padx=pad, pady=(12, 5))
        tk.Label(fld, text="저장 폴더:", font=("맑은 고딕", 9, "bold")).pack(side="left")
        self.folder_var = tk.StringVar(value=self.output_dir)
        tk.Entry(fld, textvariable=self.folder_var, state="readonly", font=("맑은 고딕", 9)).pack(side="left", fill="x", expand=True, padx=5)
        tk.Button(fld, text="변경", command=self.select_folder).pack(side="right")

        self.progress = ttk.Progressbar(self.root, mode="determinate", maximum=100)
        self.progress.pack(fill="x", padx=pad, pady=(12, 5))
        self.status_label = tk.Label(self.root, text="대기 중... 영상이나 재생목록 URL을 입력하세요.", font=("맑은 고딕", 9), fg="#555555")
        self.status_label.pack(anchor="w", padx=pad, pady=(0, 15))

    def select_folder(self):
        selected = filedialog.askdirectory(initialdir=self.output_dir)
        if selected:
            self.output_dir = selected
            self.folder_var.set(selected)

    def _start_worker_if_needed(self):
        if not self.is_downloading:
            self.stop_event.clear()
            self.is_downloading = True
            self.stop_btn.config(state="normal")
            self.resume_btn.config(state="disabled")
            threading.Thread(target=self.process_queue, daemon=True).start()

    def _enqueue_video(self, url: str, title: str = None):
        self.item_counter += 1
        item_id = self.item_counter
        display = title or url
        self.items[item_id] = {"url": url, "title": display, "status": "waiting"}
        self.queue_listbox.insert(tk.END, f"#{item_id} [대기 중] {display}")
        self.download_queue.put(item_id)
        self._start_worker_if_needed()

    def _expand_and_enqueue(self, urls: list[str], show_popup: bool = False):
        self.stop_event.clear()
        self.stop_btn.config(state="normal")
        self.root.after(0, self._update_status, 0, "링크 및 재생목록 분석 중...", "#0066cc")
        added_count = 0

        with yt_dlp.YoutubeDL({"extract_flat": "in_playlist", "quiet": True}) as ydl:
            for raw_url in urls:
                if self.stop_event.is_set():
                    break
                try:
                    info = ydl.extract_info(raw_url, download=False)
                    if info and "entries" in info:
                        for entry in info["entries"]:
                            if self.stop_event.is_set():
                                break
                            if entry:
                                vid_url = entry.get("url") or f"https://youtube.com{entry.get('id')}"
                                self.root.after(0, self._enqueue_video, vid_url, entry.get("title"))
                                added_count += 1
                    else:
                        self.root.after(0, self._enqueue_video, raw_url, info.get("title") if info else None)
                        added_count += 1
                except Exception:
                    self.root.after(0, self._enqueue_video, raw_url, None)
                    added_count += 1

        if show_popup and not self.stop_event.is_set():
            self.root.after(0, messagebox.showinfo, "불러오기 완료", f"재생목록 포함 총 {added_count}개의 영상을 대기열에 추가했습니다.")

    def add_single_url(self):
        url = self.url_entry.get().strip()
        if url:
            self.url_entry.delete(0, tk.END)
            threading.Thread(target=self._expand_and_enqueue, args=([url], False), daemon=True).start()

    def load_from_txt(self):
        path = filedialog.askopenfilename(title="URL 목록 선택", filetypes=[("텍스트 파일", "*.txt"), ("모든 파일", "*.*")])
        if not path:
            return
        lines = []
        for enc in ("utf-8", "cp949"):
            try:
                with open(path, "r", encoding=enc) as f:
                    lines = [l.strip() for l in f if l.strip() and not l.strip().startswith("#")]
                break
            except UnicodeDecodeError:
                continue
        if not lines:
            messagebox.showinfo("알림", "파일 안에 유효한 URL이 없습니다.")
            return
        threading.Thread(target=self._expand_and_enqueue, args=(lines, True), daemon=True).start()

    def stop_all_tasks(self):
        if not self.is_downloading:
            return
        self.stop_event.set()
        self.stop_btn.config(state="disabled")
        self._update_status(0, "작업을 중지하는 중...", "#d32f2f")

        while not self.download_queue.empty():
            try:
                item_id = self.download_queue.get_nowait()
                if item_id in self.items:
                    self.items[item_id]["status"] = "stopped"
                    self._update_item(item_id, f"[중지됨] {self.items[item_id]['title']}", "#d32f2f")
                self.download_queue.task_done()
            except queue.Empty:
                break

    def resume_tasks(self):
        if self.is_downloading:
            return
        requeued = 0
        for idx in range(self.queue_listbox.size()):
            item_id = self._get_item_id(self.queue_listbox.get(idx))
            item = self.items.get(item_id)
            if item and item["status"] in ("stopped", "error", "waiting"):
                item["status"] = "waiting"
                self._update_item(item_id, f"[대기 중] {item['title']}", "black")
                self.download_queue.put(item_id)
                requeued += 1

        if requeued == 0:
            messagebox.showinfo("알림", "재개할 항목이 없습니다.")
            self.resume_btn.config(state="disabled")
            return
        self._start_worker_if_needed()

    def _get_item_id(self, text: str) -> int:
        return int(text.split(" ", 1)[0][1:])

    def delete_selected_items(self):
        indices = self.queue_listbox.curselection()
        if not indices:
            messagebox.showinfo("알림", "삭제할 항목을 목록에서 먼저 선택해 주세요.")
            return
        for idx in reversed(indices):
            item_id = self._get_item_id(self.queue_listbox.get(idx))
            if self.items.get(item_id, {}).get("status") == "downloading":
                messagebox.showwarning("삭제 불가", f"다운로드 중인 항목(#{item_id})은 먼저 [전체 중지]를 눌러 주세요.")
                continue
            self.items.pop(item_id, None)
            self.queue_listbox.delete(idx)

    def clear_all_items(self):
        for idx in reversed(range(self.queue_listbox.size())):
            item_id = self._get_item_id(self.queue_listbox.get(idx))
            if self.items.get(item_id, {}).get("status") == "downloading":
                continue
            self.items.pop(item_id, None)
            self.queue_listbox.delete(idx)
        if not self.is_downloading:
            self.resume_btn.config(state="disabled")

    def _update_item(self, item_id: int, text: str, color: str = "black"):
        prefix = f"#{item_id} "
        for idx in range(self.queue_listbox.size()):
            if self.queue_listbox.get(idx).startswith(prefix):
                self.queue_listbox.delete(idx)
                self.queue_listbox.insert(idx, f"#{item_id} {text}")
                self.queue_listbox.itemconfig(idx, fg=color)
                break

    def _update_status(self, val: float, text: str, color: str = "#0066cc"):
        self.progress["value"] = val
        self.status_label.config(text=text, fg=color)

    def _on_worker_finish(self):
        self.stop_btn.config(state="disabled")
        has_resumable = any(v["status"] in ("stopped", "error", "waiting") for v in self.items.values())
        self.resume_btn.config(state="normal" if has_resumable else "disabled")
        if self.stop_event.is_set():
            self._update_status(0, "전체 작업이 중지되었습니다. [재개] 버튼으로 이어받을 수 있습니다.", "#d32f2f")
        else:
            self._update_status(100, "모든 대기열 작업이 완료되었습니다.", "green")

    def process_queue(self):
        while not self.download_queue.empty():
            if self.stop_event.is_set():
                break
            item_id = self.download_queue.get()
            if item_id not in self.items or self.items[item_id]["status"] == "stopped":
                self.download_queue.task_done()
                continue

            url = self.items[item_id]["url"]
            self.items[item_id]["status"] = "downloading"
            self.root.after(0, self._update_item, item_id, f"[확인 중] {self.items[item_id]['title']}", "#0066cc")
            self.root.after(0, self._update_status, 0, f"영상 정보 확인 중: {url}")

            try:
                self.download_single_video(item_id, url)
                if item_id in self.items:
                    self.items[item_id]["status"] = "done"
            except DownloadStoppedError:
                if item_id in self.items:
                    self.items[item_id]["status"] = "stopped"
                self.root.after(0, self._update_item, item_id, f"[중지됨] {self.items[item_id]['title']}", "#d32f2f")
            except Exception as e:
                if item_id in self.items:
                    self.items[item_id]["status"] = "error"
                self.root.after(0, self._update_item, item_id, f"[오류] {self.items[item_id]['title']}", "red")
                self.root.after(0, self._update_status, 0, f"오류 발생: {e}", "red")

            self.download_queue.task_done()

        self.is_downloading = False
        self.root.after(0, self._on_worker_finish)

    def download_single_video(self, item_id: int, url: str):
        os.makedirs(self.output_dir, exist_ok=True)

        def hook(d):
            if self.stop_event.is_set():
                raise DownloadStoppedError()
            if d["status"] == "downloading":
                total = d.get("total_bytes") or d.get("total_bytes_estimate")
                if total:
                    pct = (d.get("downloaded_bytes", 0) / total) * 100
                    self.root.after(0, self._update_status, pct, f"다운로드 중... ({pct:.1f}%)")
            elif d["status"] == "finished":
                self.root.after(0, self._update_status, 100, "영상과 오디오를 합치는 중...")

        opts = {
            "format": "bestvideo+bestaudio/best",
            "outtmpl": os.path.join(self.output_dir, "%(title)s.%(ext)s"),
            "merge_output_format": "mp4",
            "progress_hooks": [hook],
            "noplaylist": True,
        }

        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
            if self.stop_event.is_set():
                raise DownloadStoppedError()

            title = info.get("title", "video")
            self.items[item_id]["title"] = title
            final_path = os.path.splitext(ydl.prepare_filename(info))[0] + ".mp4"

            if os.path.exists(final_path):
                self.root.after(0, self._update_item, item_id, f"[건너뜀 - 이미 존재] {title}", "#888888")
                self.root.after(0, self._update_status, 100, f"이미 존재하여 건너뜀: {title}", "#555555")
                return

            self.root.after(0, self._update_item, item_id, f"[다운로드 중] {title}", "#0066cc")
            ydl.download([url])
            self.root.after(0, self._update_item, item_id, f"[완료] {title}", "green")


if __name__ == "__main__":
    root = tk.Tk()
    app = YoutubeDownloaderApp(root)
    root.mainloop()