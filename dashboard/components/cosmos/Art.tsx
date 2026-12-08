import { useId } from "react";

export type AgentId = "gekko" | "hawk" | "owl" | "beaver" | "octopus";
export type IconName =
  | "universe"
  | "agents"
  | "strategies"
  | "journal"
  | "connections"
  | "settings"
  | "arrow"
  | "close"
  | "check"
  | "plus"
  | "download"
  | "sun"
  | "moon"
  | "system"
  | "shield"
  | "sparkle"
  | "code"
  | "user"
  | "play"
  | "pause";
const icons: Record<IconName, React.ReactNode> = {
  sparkle: <path d="m12 3 2.4 6.6L21 12l-6.6 2.4L12 21l-2.4-6.6L3 12l6.6-2.4ZM20 3v4m-2-2h4" />,
  code: <path d="m8 6-6 6 6 6m8-12 6 6-6 6m-3-15-2 18" />,
  user: <><circle cx="12" cy="7" r="4"/><path d="M4 21v-3a8 8 0 0 1 16 0v3"/></>,
  play: <path d="m8 4 12 8-12 8Z" />,
  pause: <path d="M8 4v16M16 4v16" />,
  universe: (
    <>
      <circle cx="12" cy="12" r="4" />
      <ellipse cx="12" cy="12" rx="10" ry="5" transform="rotate(-35 12 12)" />
    </>
  ),
  agents: (
    <>
      <circle cx="12" cy="5" r="2" />
      <circle cx="5" cy="16" r="2" />
      <circle cx="19" cy="16" r="2" />
      <path d="m11 7-5 7m7-7 5 7M7 16h10" />
    </>
  ),
  strategies: (
    <>
      <path d="m3 17 5-7 5 4 8-10M3 21h18" />
      <circle cx="8" cy="10" r="1" />
      <circle cx="13" cy="14" r="1" />
    </>
  ),
  journal: (
    <>
      <path d="M12 5v16M3 4c4-1 6 0 9 2 3-2 5-3 9-2v15c-4-1-6 0-9 2-3-2-5-3-9-2Z" />
    </>
  ),
  connections: (
    <>
      <circle cx="5" cy="6" r="2" />
      <circle cx="19" cy="6" r="2" />
      <circle cx="12" cy="19" r="2" />
      <path d="M7 6h10M6 8l5 9m7-9-5 9" />
    </>
  ),
  settings: (
    <>
      <path d="M4 7h16M4 17h16" />
      <circle cx="9" cy="7" r="3" />
      <circle cx="16" cy="17" r="3" />
    </>
  ),
  arrow: <path d="M5 12h14m-5-5 5 5-5 5" />,
  close: <path d="m6 6 12 12M6 18 18 6" />,
  check: <path d="m5 12 4 4L19 6" />,
  plus: <path d="M12 5v14M5 12h14" />,
  download: (
    <>
      <path d="M12 3v12m-4-4 4 4 4-4M4 16v5h16v-5" />
    </>
  ),
  sun: (
    <>
      <circle cx="12" cy="12" r="4" />
      <path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1" />
    </>
  ),
  moon: <path d="M20 15A9 9 0 0 1 9 4 9 9 0 1 0 20 15Z" />,
  system: (
    <>
      <rect x="3" y="4" width="18" height="13" rx="2" />
      <path d="M8 21h8m-4-4v4" />
    </>
  ),
  shield: (
    <>
      <path d="m12 2 8 4v6c0 5-8 10-8 10S4 17 4 12V6Z" />
      <path d="m8 12 3 3 5-6" />
    </>
  ),
};
export function Icon({ name, size = 20 }: { name: IconName; size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.4"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {icons[name]}
    </svg>
  );
}
// Original connected vertices: winged hawk, owl, beaver and octopus.
const shapes: Record<
  Exclude<AgentId, "gekko">,
  { points: number[][]; lines: number[][] }
> = {
  hawk: {
    points: [
      [110, 81],
      [100, 61],
      [72, 54],
      [47, 34],
      [20, 15],
      [31, 43],
      [48, 59],
      [25, 50],
      [40, 71],
      [67, 78],
      [46, 81],
      [67, 96],
      [88, 96],
      [101, 118],
      [97, 142],
      [113, 129],
      [123, 147],
      [126, 121],
      [143, 96],
      [160, 91],
      [174, 73],
      [151, 78],
      [180, 56],
      [190, 30],
      [161, 50],
      [145, 57],
      [137, 43],
      [126, 42],
      [120, 58],
      [137, 67],
      [147, 73],
    ],
    lines: [
      [4, 3, 2, 1, 0, 12, 11, 10, 9, 8, 7, 6, 5, 4],
      [5, 2, 6, 9, 12, 0],
      [0, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 29, 0],
      [23, 25, 22, 21, 18, 0],
      [1, 28, 27, 26, 29, 30, 25],
      [13, 17],
      [6, 12],
      [9, 1],
    ],
  },
  owl: {
    points: [
      [58, 19],
      [76, 34],
      [103, 29],
      [131, 34],
      [150, 18],
      [144, 55],
      [153, 89],
      [142, 119],
      [123, 145],
      [103, 157],
      [82, 145],
      [63, 120],
      [52, 87],
      [61, 55],
      [82, 59],
      [124, 59],
      [104, 83],
      [104, 114],
      [80, 99],
      [128, 99],
      [82, 76],
      [125, 76],
      [104, 48],
    ],
    lines: [
      [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 0],
      [13, 14, 20, 16, 21, 15, 5],
      [1, 14, 22, 15, 3],
      [14, 16, 15],
      [16, 18, 11],
      [16, 19, 7],
      [18, 17, 19],
      [17, 9],
      [13, 18, 10],
      [5, 19, 8],
      [2, 22, 16],
    ],
  },
  beaver: {
    points: [
      [29, 129],
      [13, 119],
      [14, 105],
      [33, 91],
      [55, 96],
      [68, 112],
      [53, 132],
      [29, 129],
      [73, 116],
      [75, 87],
      [94, 58],
      [127, 44],
      [148, 47],
      [155, 33],
      [167, 38],
      [171, 51],
      [183, 60],
      [190, 77],
      [177, 88],
      [153, 88],
      [145, 106],
      [133, 119],
      [104, 124],
      [118, 99],
      [135, 75],
      [164, 66],
      [152, 123],
      [125, 132],
    ],
    lines: [
      [0, 1, 2, 3, 4, 5, 6, 0],
      [2, 4, 6, 3, 0, 4],
      [5, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 8],
      [11, 24, 19, 12, 15],
      [24, 25, 17],
      [10, 23, 20],
      [9, 23, 22],
      [21, 26, 27, 22],
      [19, 24, 23],
    ],
  },
  octopus: {
    points: [
      [105, 22],
      [84, 28],
      [72, 48],
      [77, 72],
      [88, 87],
      [105, 94],
      [122, 87],
      [133, 72],
      [137, 48],
      [126, 28],
      [77, 100],
      [57, 109],
      [37, 103],
      [23, 83],
      [11, 91],
      [69, 122],
      [48, 137],
      [25, 132],
      [17, 117],
      [87, 123],
      [78, 150],
      [60, 156],
      [104, 126],
      [111, 153],
      [125, 162],
      [125, 117],
      [142, 141],
      [160, 143],
      [137, 102],
      [159, 109],
      [180, 98],
      [195, 77],
      [203, 90],
      [143, 124],
      [169, 129],
      [190, 120],
    ],
    lines: [
      [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 0],
      [4, 10, 11, 12, 13, 14],
      [4, 15, 16, 17, 18],
      [5, 19, 20, 21],
      [5, 22, 23, 24],
      [6, 25, 26, 27],
      [6, 28, 29, 30, 31, 32],
      [7, 33, 34, 35],
      [3, 10, 15, 19, 22, 25, 33, 28, 7],
      [1, 8],
      [2, 7],
      [4, 6],
    ],
  },
};
export function Constellation({
  animal,
}: {
  animal: Exclude<AgentId, "gekko">;
}) {
  const id = useId().replace(/:/g, "");
  const shape = shapes[animal];
  return (
    <>
    <span className={`constellation-image image-${animal}`} aria-hidden="true" />
    <svg
      className="constellation-art"
      viewBox="0 0 215 180"
      fill="none"
      aria-hidden="true"
    >
      <defs>
        <filter
          id={`glow-${id}`}
          x="-100%"
          y="-100%"
          width="300%"
          height="300%"
        >
          <feGaussianBlur stdDeviation="2.5" />
        </filter>
      </defs>
      <g className="animal-detail" stroke="currentColor" strokeWidth=".65">
        {animal === "hawk" && <>
          {Array.from({length:13},(_,i)=><path key={i} d={`M${98-i*3} ${75+i*1.5} Q${48-i*2} ${64+i*2} ${17+i*3} ${13+i*5} Q${25+i*3} ${43+i*4} ${73+i*2} ${91+i*.9}`} />)}
          {Array.from({length:11},(_,i)=><path key={i} d={`M${130+i*1.1} ${83+i*1.4} Q${169+i*1.2} ${64+i*2} ${193-i*1.5} ${25+i*5} Q${183-i*1.2} ${64+i*3} ${144-i} ${101+i}`} />)}
          <path d="M118 66Q121 41 138 43Q149 46 153 59L144 56Q149 65 145 70M103 114L94 145Q102 151 109 128L109 153Q117 159 118 130L124 151Q133 151 128 120" />
          <circle cx="137" cy="51" r="1.8" fill="currentColor"/>
        </>}
        {animal === "owl" && <>
          <path d="M58 19Q74 37 103 29Q129 37 150 18L144 55Q162 90 142 119Q128 153 103 157Q78 153 63 120Q43 87 61 55Z"/>
          <ellipse cx="82" cy="62" rx="15" ry="19"/><ellipse cx="125" cy="62" rx="15" ry="19"/>
          <circle cx="82" cy="62" r="5"/><circle cx="125" cy="62" r="5"/><path d="M99 77L104 91L110 77M63 82Q68 117 88 142M144 82Q139 117 120 142"/>
        </>}
        {animal === "beaver" && <>
          <path d="M68 112Q60 75 96 56Q124 39 148 47Q150 30 163 35Q173 40 171 51Q190 58 191 76Q179 92 153 88L145 106Q152 107 157 114L140 113Q135 122 125 125L151 130L105 131L73 120Q43 147 15 125Q-1 100 31 91Q50 86 68 112Z"/>
          {Array.from({length:8},(_,i)=><path key={i} d={`M${15+i*6} ${99+i*.7}l-8 25M${17+i*5} ${128-i*.1}l-8 -27`}/>)}
          <circle cx="172" cy="66" r="2" fill="currentColor"/><path d="M177 81l-2 8m-3-8-2 7M149 52q-12 10-5 19"/>
        </>}
        {animal === "octopus" && <>
          <path d="M88 87C57 55 78 21 105 22C140 22 148 55 122 87"/>
          {["M88 87C75 119 49 117 36 93S5 76 11 96", "M90 91C72 141 29 154 17 122S37 101 48 113", "M98 95C89 120 92 162 68 166S48 145 62 149", "M105 95C99 134 112 175 134 161S136 142 129 145", "M113 92C122 122 146 158 170 141S170 113 163 125", "M122 87C147 111 164 109 178 88S205 76 203 94", "M122 96C158 148 205 131 187 109"].map((d,i)=><path key={i} d={d}/>)}
          <ellipse cx="93" cy="82" rx="4" ry="7"/><ellipse cx="118" cy="82" rx="4" ry="7"/>
        </>}
      </g>
      <g className="constellation-lines">
        {shape.lines.map((line, i) => (
          <polyline
            key={i}
            points={line.map((n) => shape.points[n].join(",")).join(" ")}
            stroke="currentColor"
            strokeWidth=".8"
          />
        ))}
      </g>
      <g filter={`url(#glow-${id})`} opacity=".85">
        {shape.points.map(([x, y], i) => (
          <circle
            key={i}
            cx={x}
            cy={y}
            r={i % 4 === 0 ? 5 : 2.7}
            fill="currentColor"
          />
        ))}
      </g>
      {shape.points.map(([x, y], i) => (
        <g key={i} className="constellation-star">
          <circle
            cx={x}
            cy={y}
            r={i % 4 === 0 ? 1.9 : 1.1}
            fill="var(--star-core, currentColor)"
          />
          {i % 7 === 0 && (
            <path
              d={`M${x - 8} ${y}h16M${x} ${y - 8}v16`}
              stroke="currentColor"
              strokeWidth=".6"
              opacity=".8"
            />
          )}
        </g>
      ))}
    </svg>
    </>
  );
}
export function BlackHole() {
  const id = useId().replace(/:/g, "");
  return (
    <div className="black-hole" aria-hidden="true">
      <span className="singularity-image" />
      <svg className="singularity" viewBox="0 0 360 280" fill="none">
        <defs>
          <radialGradient id={`aura-${id}`}><stop stopColor="#ffe0af" stopOpacity=".55"/><stop offset=".4" stopColor="#c184ff" stopOpacity=".2"/><stop offset="1" stopColor="#7651c9" stopOpacity="0"/></radialGradient>
          <linearGradient id={`disk-${id}`} x1="0" y1="0" x2="1" y2="1"><stop stopColor="#9b8bff" stopOpacity=".1"/><stop offset=".34" stopColor="#ffd09b"/><stop offset=".52" stopColor="#fff9e6"/><stop offset=".7" stopColor="#ffcfab"/><stop offset="1" stopColor="#9774fa" stopOpacity=".05"/></linearGradient>
          <filter id={`blur-${id}`} x="-70%" y="-70%" width="240%" height="240%"><feGaussianBlur stdDeviation="4"/></filter>
          <filter id={`bloom-${id}`} x="-70%" y="-70%" width="240%" height="240%"><feGaussianBlur stdDeviation="11"/></filter>
          <linearGradient id={`fire-${id}`}><stop stopColor="#ab5120" stopOpacity="0"/><stop offset=".2" stopColor="#f9ab58"/><stop offset=".42" stopColor="#fff4ce"/><stop offset=".6" stopColor="#fffdf1"/><stop offset=".82" stopColor="#ffc16d"/><stop offset="1" stopColor="#b9512c" stopOpacity="0"/></linearGradient>
        </defs>
        <ellipse cx="180" cy="138" rx="168" ry="135" fill={`url(#aura-${id})`}/>
        <g transform="rotate(-9 180 140)">
          <circle cx="180" cy="135" r="73" stroke="#f4a457" strokeWidth="20" opacity=".55" filter={`url(#bloom-${id})`}/>
          <path d="M94 145C95 34 266 34 267 145" stroke="#ffca81" strokeWidth="16" filter={`url(#blur-${id})`}/>
          {Array.from({length:28},(_,i)=><path key={i} d={`M${96-i*.42} 146C${100-i*.9} ${32-i*.55} ${260+i*.9} ${32-i*.55} ${264+i*.42} 146`} stroke={i%4===0?"#fff6d6":"#eca564"} strokeWidth={i%5===0?1.4:.55} opacity={.85-i*.022}/>)}
          <circle cx="180" cy="135" r="68" fill="#000104" stroke="#ffde9e" strokeWidth="1.4"/>
          <path d="M110 150C115 226 245 226 250 150" stroke="#eaba79" strokeWidth="6" opacity=".65" filter={`url(#blur-${id})`}/>
          {Array.from({length:12},(_,i)=><path key={i} d={`M${109-i*.35} 149C117 ${216+i*.75} 243 ${216+i*.75} ${251+i*.35} 149`} stroke="#f8c788" strokeWidth=".65" opacity={.7-i*.045}/>)}
          <ellipse cx="180" cy="149" rx="163" ry="12" fill={`url(#fire-${id})`} filter={`url(#bloom-${id})`}/>
          <path d="M5 148Q94 134 180 144T355 148" stroke={`url(#fire-${id})`} strokeWidth="11" filter={`url(#blur-${id})`}/>
          <g className="disk-filaments">
            {Array.from({length:32},(_,i)=><path key={i} d={`M${3+i%3*3} ${140+i*.57}Q93 ${125+i*.85} 180 ${139+i*.58}T${357-i%4*3} ${140+i*.57}`} stroke={`url(#fire-${id})`} strokeWidth={i%7===0?1.4:.5} opacity={.45+(i%5)*.1}/>)}
          </g>
          <path d="M37 148Q109 143 180 150T323 150" stroke="#fffae4" strokeWidth="1"/>
        </g>
      </svg>
    </div>
  );
}
export function Starfield() {
  const id = useId().replace(/:/g, "");
  return (
    <svg
      className="starfield"
      viewBox="0 0 1200 650"
      preserveAspectRatio="none"
      aria-hidden="true"
    >
      <defs><filter id={`nebula-${id}`} x="-40%" y="-40%" width="180%" height="180%"><feTurbulence type="fractalNoise" baseFrequency=".012" numOctaves="3" seed="8" result="noise"/><feColorMatrix in="noise" type="matrix" values="0 0 0 0 1 0 0 0 0 1 0 0 0 0 1 1.8 0 0 0 -.55" result="cloudMask"/><feComposite in="SourceGraphic" in2="cloudMask" operator="in" result="cloud"/><feDisplacementMap in="cloud" in2="noise" scale="85"/><feGaussianBlur stdDeviation="2"/></filter>
        <linearGradient id={`stream-${id}`}><stop stopColor="#5b8dff" stopOpacity=".08"/><stop offset=".45" stopColor="#ac9bff"/><stop offset=".52" stopColor="#ffdbb0"/><stop offset="1" stopColor="#8272ff" stopOpacity=".12"/></linearGradient>
      </defs>
      <g className="nebula-cloud" filter={`url(#nebula-${id})`}>
        {Array.from({length:32},(_,i)=><ellipse key={i} cx={(i*137)%1200} cy={40+((i*79)%560)} rx={65+i%4*23} ry={12+i%3*12} fill={i%3===0?"#286aaa":"#6651a6"} opacity=".4" transform={`rotate(-25 ${(i*137)%1200} ${40+((i*79)%560)})`}/>)}
      </g>
      {Array.from({ length: 1600 }, (_, i) => (
        <circle
          key={i}
          cx={(i * 137.508) % 1200}
          cy={(i * i * 73.31 + 51) % 650}
          r={i % 47 === 0 ? 2 : i % 5 === 0 ? 1 : 0.55}
          opacity={0.16 + (i % 6) * 0.1}
          fill="currentColor"
        />
      ))}
      {Array.from({length:24},(_,i)=>{const x=(i*137.508)%1200,y=(i*i*73.31+51)%650;return <g key={i} className="star-flare" transform={`translate(${x} ${y})`}><path d="M-7 0H7M0-7V7" stroke="currentColor" strokeWidth=".5"/><circle r="2" fill="#e9edff"/></g>})}
      <g className="accretion-streams" fill="none" stroke={`url(#stream-${id})`}>
        {Array.from({length:22},(_,i)=><g key={i} opacity={.18+(i%4)*.14} strokeWidth={i%5===0?1.4:.55}>
          <path d={`M260 ${170+i*1.1}C420 ${290+i*2} 430 ${120+i*4} 600 305S790 ${100+i*3} 930 ${165+i*1.4}`}/>
          <path d={`M260 ${463+i}C430 ${540-i*2} 460 ${305+i*3} 600 305S800 ${550-i*3} 935 ${455+i}`}/>
        </g>)}
      </g>
    </svg>
  );
}
