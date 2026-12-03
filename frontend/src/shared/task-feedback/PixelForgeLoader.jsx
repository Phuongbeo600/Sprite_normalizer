import React from 'react';

/** Small integer-coordinate SVG; animation is entirely CSS and requires no bitmap asset. */
export default function PixelForgeLoader() {
  return <svg className="pixel-forge" viewBox="0 0 96 72" fill="none" shapeRendering="crispEdges" aria-hidden="true">
    <ellipse cx="48" cy="66" rx="30" ry="3" fill="#06050c" opacity=".5" />
    <path d="M14 40h68v6H70v6H58v10h10v5H29v-5h11V52H28v-5H20v-3h-6z" fill="#55506f" />
    <path d="M14 40h68v4H20v-1h-6zM40 52h18v4H40zM29 62h39v3H29z" fill="#a39abd" />
    <path d="M28 45h42v5H58v12H47V51H35z" fill="#756b92" />
    <path d="M54 52h4v10h10v5H54z" fill="#39344d" />
    <g className="pixel-forge-ingot">
      <path d="M35 34h23v3h6v5H31v-5h4z" fill="#ee7836" />
      <path d="M35 34h23v3H35zM31 37h29v2H31z" fill="#ffe49a" />
      <path d="M35 40h29v2H35z" fill="#c44336" />
    </g>
    <g className="pixel-forge-hammer">
      <path d="m47 23 25-18 4 6-25 18z" fill="#9b573d" />
      <path d="m49 23 23-16 2 2-23 17z" fill="#d68d58" />
      <path d="m68 7 4-3 5 7-4 3zM59 13l3-2 5 7-3 2z" fill="#603a37" />
      <path d="m31 13 12-8 3 4 4-2 13 19-4 3 2 4-12 8-3-4-4 2-13-19 4-3z" fill="#77758f" />
      <path d="m31 13 12-8 3 4-12 8zM29 20l4-3 13 19-4 3z" fill="#d9d4ec" />
      <path d="m46 10 4-3 13 19-4 3zM49 37l10-8 2 4-12 8z" fill="#4d4965" />
      <path d="m35 17 9-6 11 16-9 6z" fill="#aaa4c2" />
    </g>
    <g className="pixel-forge-sparks" fill="#ffb64e">
      <path d="M21 27h3v3h-3zM25 33h2v2h-2zM66 29h3v3h-3zM73 23h2v2h-2zM62 19h2v3h-2z" />
      <path d="M18 19h2v2h-2zM77 34h2v2h-2z" fill="#ffe4a6" />
    </g>
  </svg>;
}
