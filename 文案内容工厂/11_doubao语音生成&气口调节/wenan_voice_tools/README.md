# 11 Voice Pause Cleanup 
 
This tool batch-processes audio files under the 11_doubao voice folder. 
 
It reuses the same silence-compression logic and default parameters from C:\cutting\shrink_silence.py. 
 
Default behavior: 
- input: all supported audio files under the product root 
- output: out\ 
- source files are kept unchanged 
- output filenames append _shrinked 
- unchanged outputs are skipped by default 

Current directory meaning:
- `11_doubao语音生成&气口调节\商品名\*.wav`: raw voice files waiting for cleanup
- `11_doubao语音生成&气口调节\out\商品名\*_shrinked.wav`: final cleaned deliverables
- files under `doubao_voice_cloning2_demo\out\*.wav` are upstream TTS outputs and are not final cleaned files

Recommended handoff flow for a single script:
1. Generate raw wav with `doubao_voice_cloning2_demo/scripts/run_tts.py`
2. Copy the raw wav into `11_doubao语音生成&气口调节\商品名\编号.wav`
3. Run this cleanup tool
4. Deliver the file from `out\商品名\编号_shrinked.wav`
 
Usage: 
- double-click run_build_voice_pause_cleanup.bat 
