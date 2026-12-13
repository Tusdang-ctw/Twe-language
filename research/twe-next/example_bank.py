"""Small independently authored examples for retrieval by public request keywords.
No benchmark IDs, private checks, or reference programs are loaded here."""
from pathlib import Path
import re
ROOT=Path(__file__).resolve().parent
EXAMPLES={
'collect':'''game "Pebble Trail"
world 2d [32,18]
var pebbles = 0
var clock = 12
actor walker
  at: [-12,3]
  move: "player"
  speed: 7
actor pebble
  at: [-8,3]
  shape: "ball"
  grid: [6,1,2.5]
hud "Pebbles {pebbles}"
hud "Clock {clock}"
on touch walker pebble
  set pebbles = pebbles + 1
  remove other
on every 1
  set clock = clock - 1
on tick
  when clock <= 0
  lose
on tick
  when pebbles == 6
  win
''',
'spawn':'''game "Bubble Fountain"
world 2d [28,20]
var bubbles = 0
actor pilot
  at: [-10,2]
  move: "player"
  speed: 6
actor bubble
  at: [1,3]
  grid: [0,0,1]
  shape: "ball"
hud "Bubbles {bubbles}"
on every 4
  spawn bubble at [1,3]
on touch pilot bubble
  set bubbles = bubbles + 1
  remove other
on tick
  when bubbles >= 5
  win
''',
'chase':'''game "Firefly Field"
world 3d [34,22]
var shields = 4
actor explorer
  at: [0,4]
  move: "player"
  speed: 7
actor firefly
  at: [-9,-5]
  grid: [4,1,6]
  move: "chase"
  speed: 1.5
hud "Shields {shields}"
on touch explorer firefly
  set shields = shields - 1
  remove other
on tick
  when shields <= 0
  lose
on tick
  when time >= 18
  win
''',
'keys':'''game "Signal Desk"
world 2d [8,6]
var signal = 1
var online = true
hud "Signal {signal}"
hud "Online {online}"
on press KeyF
  set online = not online
on press KeyW
  when online
  set signal = min(signal + 3, 10)
on press KeyS
  set signal = max(signal - 2, 0)
on press Enter
  when signal == 10
  win
''',
'clock':'''game "Weather Clock"
world 2d [8,6]
var seconds = 0
var running = false
hud "Seconds {seconds}"
on start
  set running = true
on every 1
  when running
  set seconds = seconds + 1
on tick
  when seconds >= 12
  win
''',
'scene':'''game "Quiet Courtyard"
world 3d [32,24]
actor walker
  at: [-6,3]
  move: "player"
  speed: 7
actor fence
  at: [0,4]
  size: [2,3,8]
  solid: true
actor sculpture
  at: [9,-4]
  size: [2,2,2]
  shape: "ball"
''',
'touch':'''game "Gallery"
world 3d [26,18]
var visits = 0
actor visitor
  at: [-7,3]
  move: "player"
  speed: 6
actor sculpture
  at: [4,3]
  size: [3,2,3]
hud "Visits {visits}"
on touch visitor sculpture
  set visits = visits + 1
on tick
  when visits >= 4
  win
'''
}
def choose(text):
 t=text.lower()
 if re.search(r'\b(?:spawn|spawning|spawn-only)\b',t):return 'spawn'
 if re.search(r'\b(?:chasers?|pursue|chase|survive|lives)\b',t):return 'chase'
 if re.search(r'\b(?:pickups?|collect(?:ibles?|ed|ing)?)\b',t) and re.search(r'\b(?:spaced|spacing|countdown|seconds)\b',t):return 'collect'
 if re.search(r'\b(?:press|toggle|holding|key presses)\b',t):return 'keys'
 if re.search(r'\b(?:touch|contact|entry|entries|visits)\b',t):return 'touch'
 if re.search(r'\b(?:timer|timed|seconds|countdown|on start)\b',t):return 'clock'
 return 'scene'
def prompt(text):
 base=(ROOT/'AI_PROMPT_ORIGINAL.txt').read_text(encoding='utf-8')
 if re.search(r'(?m)^game "',text):return base,'original-repair'
 k=choose(text)
 guide=base.split('Example of complete code:')[0]
 guide=guide.replace('Use an appropriate objective, clear HUD, and a real win/lose condition when requested.','Implement only requested mechanics, exact names and numbers. Do not invent actors, state, HUD or victory rules. Every requested count, speed and size must be explicit. The example illustrates syntax, not the requested game.')
 return guide+'Example of complete code:\n'+EXAMPLES[k],k
