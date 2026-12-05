import os
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import yt_dlp


class YoutubeDownloaderApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("유튜브 다운로더")
        self.root.geometry("500x260")
        self.root.resizable(False, False)

        # 기본 저장 경로
        self.output_dir = os.path.abspath("./downloads")

        self._setup_ui()

    def _setup_ui(self):
        pad_x = 20

        # 1. URL 입력 영역
        tk.Label(self.root, text="유튜브 URL:", font=("맑은 고딕", 10, "bold")).pack(
            anchor="w", padx=pad_x, pady=(15, 5)
        )
        self.url_entry = tk.Entry(self.root, font=("맑은 고딕", 10))
        self.url_entry.pack(fill="x", padx=pad_x)

        # 2. 저장 폴더 선택 영역
        tk.Label(self.root, text="저장 폴더:", font=("맑은 고딕", 10, "bold")).pack(
            anchor="w", padx=pad_x, pady=(12, 5)
        )
        folder_frame = tk.Frame(self.root)
        folder_frame.pack(fill="x", padx=pad_x)

        self.folder_var = tk.StringVar(value=self.output_dir)
        folder_entry = tk.Entry(
            folder_frame, textvariable=self.folder_var, state="readonly", font=("맑은 고딕", 9)
        )
        folder_entry.pack(side="left", fill="x", expand=True, padx=(0, 5))

        tk.Button(folder_frame, text="폴더 변경", command=self.select_folder).pack(side="right")

        # 3. 진행률 바 및 상태 텍스트
        self.progress = ttk.Progressbar(self.root, mode="determinate", maximum=100)
        self.progress.pack(fill="x", padx=pad_x, pady=(18, 5))

        self.status_label = tk.Label(
            self.root, text="대기 중...", font=("맑은 고딕", 9), fg="#555555"
        )
        self.status_label.pack(anchor="w", padx=pad_x)

        # 4. 다운로드 버튼
        self.download_btn = tk.Button(
            self.root,
            text="다운로드 시작",
            font=("맑은 고딕", 10, "bold"),
            bg="#0066cc",
            fg="white",
            height=2,
            command=self.start_download_thread,
        )
        self.download_btn.pack(fill="x", padx=pad_x, pady=(12, 15))

    def select_folder(self):
        selected = filedialog.askdirectory(initialdir=self.output_dir)
        if selected:
            self.output_dir = selected
            self.folder_var.set(selected)

    def start_download_thread(self):
        url = self.url_entry.get().strip()
        if not url:
            messagebox.showwarning("입력 오류", "유튜브 URL을 입력해 주세요.")
            return

        # 다운로드 중 버튼 비활성화
        self.download_btn.config(state="disabled", text="다운로드 중...")
        self.progress["value"] = 0
        self.status_label.config(text="영상 정보를 가져오는 중...", fg="#0066cc")

        # UI 멈춤 방지를 위해 백그라운드 스레드에서 실행
        thread = threading.Thread(target=self.download_video, args=(url,), daemon=True)
        thread.start()

    def progress_hook(self, d):
        if d["status"] == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate")
            downloaded = d.get("downloaded_bytes", 0)
            if total:
                percent = (downloaded / total) * 100
                self.root.after(0, self._update_progress, percent, f"다운로드 중... ({percent:.1f}%)")
        elif d["status"] == "finished":
            self.root.after(0, self._update_progress, 100, "영상과 오디오를 합치는 중...")

    def _update_progress(self, value, text):
        self.progress["value"] = value
        self.status_label.config(text=text)

    def download_video(self, url: str):
        os.makedirs(self.output_dir, exist_ok=True)
        ydl_opts = {
            "format": "bestvideo+bestaudio/best",
            "outtmpl": os.path.join(self.output_dir, "%(title)s.%(ext)s"),
            "merge_output_format": "mp4",
            "progress_hooks": [self.progress_hook],
            "noplaylist": True,
        }

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([url])
            self.root.after(0, self._on_complete, True, "다운로드가 완료되었습니다!")
        except Exception as e:
            self.root.after(0, self._on_complete, False, f"오류 발생: {e}")

    def _on_complete(self, success: bool, message: str):
        self.download_btn.config(state="normal", text="다운로드 시작")
        if success:
            self.status_label.config(text="완료!", fg="green")
            self.url_entry.delete(0, tk.END)
            messagebox.showinfo("완료", message)
        else:
            self.status_label.config(text="실패", fg="red")
            messagebox.showerror("오류", message)


if __name__ == "__main__":
    root = tk.Tk()
    app = YoutubeDownloaderApp(root)
    root.mainloop()