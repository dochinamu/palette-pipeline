#!/bin/zsh
# usage: fetch_shot.sh <shot_id> <result_url>   (downloads clip, writes prompt, makes ref-vs-gen compare sheet)
set -e
cd "$(dirname "$0")"
id=$1; url=$2
curl -sSf -o assets/clips/$id.mp4 "$url"
read from len < <(python3 -c "import json,sys;d=json.load(open('shots.json'));s=[x for x in d['shots'] if x['id']=='$id'][0];print(s['slot'][0],round(s['slot'][1]-s['slot'][0],2));open('assets/clips/$id.prompt.txt','w').write((s.get('prompt_override') or d['setting_prefix']+' '+s['action'])+'\n')")
fps=$(python3 -c "print(round(4/max($len,0.5),3))")
ffmpeg -v error -y -ss $from -t $len -i ../reference/source.mp4 -vf "fps=$fps,scale=240:-1,tile=4x1" -frames:v 1 /private/tmp/claude-501/-Users-hyeeun-Documents-ys-12-palette-pipeline/8b9eecaa-44ac-4c3b-8d06-0391eaf6c4d9/scratchpad/ref_$id.jpg 2>/dev/null || true
ffmpeg -v error -y -i assets/clips/$id.mp4 -vf "fps=1,scale=240:-1,tile=4x1" -frames:v 1 /private/tmp/claude-501/-Users-hyeeun-Documents-ys-12-palette-pipeline/8b9eecaa-44ac-4c3b-8d06-0391eaf6c4d9/scratchpad/gen_$id.jpg
ffmpeg -v error -y -i /private/tmp/claude-501/-Users-hyeeun-Documents-ys-12-palette-pipeline/8b9eecaa-44ac-4c3b-8d06-0391eaf6c4d9/scratchpad/ref_$id.jpg -i /private/tmp/claude-501/-Users-hyeeun-Documents-ys-12-palette-pipeline/8b9eecaa-44ac-4c3b-8d06-0391eaf6c4d9/scratchpad/gen_$id.jpg -filter_complex vstack reference_notes/cmp_$id.jpg
ffprobe -v error -show_entries format=duration -of csv=p=0 assets/clips/$id.mp4
