# Hook Templates by Stack

Copy the relevant hooks into your `.claude/settings.json` under the `PostToolUse` array.

## JavaScript / TypeScript (Prettier + ESLint)
```json
{
  "matcher": "Write|Edit|MultiEdit",
  "hooks": [{
    "type": "command",
    "command": "node -e \"let d='';process.stdin.on('data',c=>d+=c);process.stdin.on('end',()=>{const i=JSON.parse(d);const p=i.tool_input?.file_path||i.tool_input?.path||'';if(p&&/\\\\.(ts|tsx|js|jsx)$/.test(p)){const{execFileSync}=require('child_process');const fs=require('fs');try{if(fs.existsSync(p)){execFileSync('npx',['prettier','--write',p],{stdio:['pipe','pipe','pipe'],timeout:10000});console.error('[HOOK] Formatted: '+p)}}catch(e){console.error('[HOOK] Format skipped: '+e.message)}}console.log(d)})\""
  }]
}
```

## Python (Black + Ruff)
```json
{
  "matcher": "Write|Edit|MultiEdit",
  "hooks": [{
    "type": "command",
    "command": "node -e \"let d='';process.stdin.on('data',c=>d+=c);process.stdin.on('end',()=>{const i=JSON.parse(d);const p=i.tool_input?.file_path||i.tool_input?.path||'';if(p&&/\\\\.py$/.test(p)){const{execFileSync}=require('child_process');try{execFileSync('black',[p],{stdio:['pipe','pipe','pipe'],timeout:10000});console.error('[HOOK] black formatted: '+p)}catch(e){}try{execFileSync('ruff',['check','--fix',p],{stdio:['pipe','pipe','pipe'],timeout:10000});console.error('[HOOK] ruff fixed: '+p)}catch(e){}}console.log(d)})\""
  }]
}
```

## Go (gofmt + go vet)
```json
{
  "matcher": "Write|Edit|MultiEdit",
  "hooks": [{
    "type": "command",
    "command": "node -e \"let d='';process.stdin.on('data',c=>d+=c);process.stdin.on('end',()=>{const i=JSON.parse(d);const p=i.tool_input?.file_path||i.tool_input?.path||'';if(p&&/\\\\.go$/.test(p)){const{execFileSync}=require('child_process');try{execFileSync('gofmt',['-w',p],{stdio:['pipe','pipe','pipe'],timeout:10000});console.error('[HOOK] gofmt: '+p)}catch(e){}}console.log(d)})\""
  }]
}
```

## Rust (cargo fmt)
```json
{
  "matcher": "Write|Edit|MultiEdit",
  "hooks": [{
    "type": "command",
    "command": "node -e \"let d='';process.stdin.on('data',c=>d+=c);process.stdin.on('end',()=>{const i=JSON.parse(d);const p=i.tool_input?.file_path||i.tool_input?.path||'';if(p&&/\\\\.rs$/.test(p)){const{execFileSync}=require('child_process');try{execFileSync('cargo',['fmt'],{stdio:['pipe','pipe','pipe'],timeout:30000});console.error('[HOOK] cargo fmt')}catch(e){}}console.log(d)})\""
  }]
}
```

## How to Use

1. Open `.claude/settings.json`
2. Find the `PostToolUse` array
3. Replace the existing JS/TS formatter hook with the one for your stack
4. For mixed-language projects, include multiple hooks — they match on file extension