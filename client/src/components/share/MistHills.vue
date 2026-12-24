<script setup lang="ts">
import { useId } from 'vue';
const wash = useId();
</script>
<template>
  <svg viewBox="0 0 360 234" aria-hidden="true" preserveAspectRatio="none">
    <defs>
      <filter :id="wash" x="-30%" width="160%" height="150%">
        <feTurbulence baseFrequency=".052 .17" type="fractalNoise" numOctaves="3" result="mist" />
        <feDisplacementMap in="SourceGraphic" in2="mist" scale="14" />
      </filter>
    </defs>
    <circle cx="257" cy="68" r="29" fill="var(--spark-danger)" opacity=".26" />
    <g :filter="'url(#' + wash + ')'" fill="currentColor">
      <path d="M-12 57L14 35 62 73 90 51 144 100 170 78 228 99 297 50 316 75 375 32V143H-12" opacity=".14" />
      <path d="M-10 70L74 124 117 98 191 142 301 90 339 111 378 90V204L195 172 38 172Z" opacity=".23" />
      <path
        d="M-20 91Q56 114 93 146L188 172 136 185 21 175 -18 195ZM370 91L325 141L279 154L205 182L373 176Z"
        opacity=".4"
      />
      <path d="M-10 151L61 198L147 214L-10 241M379 138L274 198L214 208L378 197" opacity=".6" />
    </g>
    <g fill="none" stroke="currentColor" stroke-linecap="round">
      <path
        d="M104 46Q115 45 120 52Q123 43 132 42M158 26Q168 25 172 31Q176 24 185 22M164 65Q171 63 174 68Q179 63 183 64"
        stroke-width="2.5"
      />
      <path d="M25 184H123M119 189H211M149 196H189M210 191H267M79 209H208" opacity=".46" />
    </g>
  </svg>
</template>
