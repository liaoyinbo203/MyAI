from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import re
import yt_dlp
import os
import glob

app = FastAPI()

# 配置CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 在生产环境中应该设置具体的前端域名
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class ExtractRequest(BaseModel):
    url: str

def validate_youtube_url(url: str) -> bool:
    patterns = [
        r'https?://(?:www\.)?youtube\.com/watch\?v=[\w-]+',
        r'https?://(?:www\.)?youtu\.be/[\w-]+',
        r'https?://(?:www\.)?youtube\.com/embed/[\w-]+'
    ]
    return any(re.match(pattern, url.strip()) for pattern in patterns)

def extract_subtitles(url: str) -> str:
    ydl_opts = {
        'skip_download': True,
        'writesubtitles': True,
        'writeautomaticsub': True,
        'quiet': True,
        'no_warnings': True,
        'outtmpl': 'subtitle.%(ext)s',
        'subtitleslangs': ['zh-Hans', 'zh-Hant', 'en']
    }
    
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            
            # 检查 info 是否为 None
            if info is None:
                raise Exception("Failed to extract video information")
            
            # 直接检查是否有生成的字幕文件
            for ext in ['vtt', 'srt']:
                subtitle_file = f'subtitle.{ext}'
                if os.path.exists(subtitle_file):
                    with open(subtitle_file, 'r', encoding='utf-8', errors='replace') as f:
                        subtitles = f.read()
                    os.remove(subtitle_file)
                    return subtitles
            
            # 尝试获取其他可能的字幕文件
            subtitle_files = glob.glob('subtitle.*')
            for subtitle_file in subtitle_files:
                if os.path.exists(subtitle_file):
                    try:
                        with open(subtitle_file, 'r', encoding='utf-8', errors='replace') as f:
                            subtitles = f.read()
                        os.remove(subtitle_file)
                        return subtitles
                    except:
                        # 如果读取失败，继续尝试其他文件
                        try:
                            os.remove(subtitle_file)
                        except:
                            pass
            
            raise Exception("No subtitles available in Chinese or English")
    except Exception as e:
        # Clean up any temporary files
        for ext in ['vtt', 'srt']:
            subtitle_file = f'subtitle.{ext}'
            if os.path.exists(subtitle_file):
                try:
                    os.remove(subtitle_file)
                except:
                    pass
        # Clean up any other subtitle files
        subtitle_files = glob.glob('subtitle.*')
        for subtitle_file in subtitle_files:
            try:
                os.remove(subtitle_file)
            except:
                pass
        raise Exception(f"Error extracting subtitles: {str(e)}")

@app.get("/health")
async def health_check():
    return {"status": "ok"}

@app.post("/extract")
async def extract_subtitles_endpoint(request: ExtractRequest):
    url = request.url
    
    if not validate_youtube_url(url):
        raise HTTPException(status_code=400, detail="Invalid YouTube URL")
    
    try:
        subtitles = extract_subtitles(url)
        return {"subtitles": subtitles}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
