# Mac mini Migration Guide 
 
1. Recommended files to read 
- README.md 
- config.yml 
- scripts\pipeline.py 
- scripts\asr_client.py 
- scripts\deepseek_seg.py 
- doubao_asr_stream_demo.py 
 
2. Required env vars 
- DOUBAO_APP_ID 
- DOUBAO_ACCESS_KEY 
- DOUBAO_RESOURCE_ID 
- DEEPSEEK_API_KEY 
- optional: DEEPSEEK_BASE_URL 
- optional: DOUBAO_WS_URL 
 
3. Recommended setup on Mac mini 
brew install python ffmpeg 
python3 -m venv .venv 
source .venv/bin/activate 
pip install -r requirements.txt 
 
4. Recommended usage 
Put input videos in in/ and run: 
python3 -m scripts.pipeline --config config.yml 
 
5. ASR endpoint 
wss://openspeech.bytedance.com/api/v3/sauc/bigmodel_nostream 
 
6. DeepSeek-compatible base URL 
https://ark.cn-beijing.volces.com/api/v3 
 
7. Notes 
Use scripts/ versions as the primary implementation. 
The root doubao_asr_stream_demo.py contains hard-coded fields and should be converted to env vars before long-term use. 
If this zip will be shared, rotate secrets first.
