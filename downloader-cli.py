import yt_dlp


def download_video(url: str, output_dir: str = "./downloads") -> None:
    ydl_opts = {
        "format": "bestvideo+bestaudio/best",
        "outtmpl": f"{output_dir}/%(title)s.%(ext)s",
        "merge_output_format": "mp4",
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download([url])


if __name__ == "__main__":
    video_url = input("유튜브 URL을 입력하세요: ").strip()
    if video_url:
        download_video(video_url)
        print("다운로드가 완료되었습니다.")