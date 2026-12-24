<script setup lang="ts">
import { ref, useId } from 'vue';
defineProps<{ label?: string }>();
const flash = ref(0);
const uid = 'spark' + useId().replaceAll('-', '');
</script>
<template>
  <div class="book">
    <svg viewBox="330 0 1842 724" aria-hidden="true">
      <defs>
        <filter
          :id="uid + 'bleed'"
          x="-10%"
          y="-12%"
          width="120%"
          height="124%"
          color-interpolation-filters="sRGB"
        >
          <feTurbulence type="fractalNoise" baseFrequency=".09 .16" numOctaves="3" seed="45" result="grain" />
          <feDisplacementMap
            in="SourceGraphic"
            in2="grain"
            xChannelSelector="R"
            yChannelSelector="G"
            scale="3.1"
          />
        </filter>
        <filter
          :id="uid + 'edge'"
          x="-10%"
          y="-20%"
          width="120%"
          height="140%"
          color-interpolation-filters="sRGB"
        >
          <feTurbulence
            type="fractalNoise"
            baseFrequency=".027 .071"
            numOctaves="4"
            seed="18"
            result="noise"
          />
          <feDisplacementMap
            in="SourceGraphic"
            in2="noise"
            xChannelSelector="R"
            yChannelSelector="G"
            scale="52"
          />
        </filter>
        <filter
          :id="uid + 'papergrain'"
          x="0"
          y="0"
          width="100%"
          height="100%"
          color-interpolation-filters="sRGB"
        >
          <feTurbulence type="fractalNoise" baseFrequency=".19 .32" numOctaves="4" seed="22" result="n" />
          <feColorMatrix type="saturate" values="0" />
          <feComponentTransfer>
            <feFuncR type="linear" slope="1.9" intercept="-.45" />
            <feFuncG type="linear" slope="1.9" intercept="-.45" />
            <feFuncB type="linear" slope="1.9" intercept="-.45" />
          </feComponentTransfer>
        </filter>
        <filter :id="uid + 'dry'" x="-10%" y="-10%" width="120%" height="120%">
          <feTurbulence type="fractalNoise" baseFrequency=".11 .08" numOctaves="3" result="n" seed="7" />
          <feDisplacementMap
            in="SourceGraphic"
            in2="n"
            xChannelSelector="R"
            yChannelSelector="G"
            scale="12"
          />
        </filter>
        <path :id="uid + 'silhouette'" d="M344 458L485 429 346 413 626 364 527 338 740 284 638 253 801 224 809 201 960 190 872 169 1138 98 1260 115 1386 85 1352 66 1540 57 1626 74 1814 34 1967 80 2040 144 1990 184 2139 236 2070 263 2160 322 2099 380 2140 403 2088 473 2130 527 2012 545 2084 582 1831 585 1888 620 1663 596 1558 663 1381 608 1252 653 1314 611 1005 644 1105 594 814 609 885 566 574 562 720 523 418 515 600 478Z" />
        <mask :id="uid + 'coastline'" maskUnits="userSpaceOnUse" x="0" y="0" width="2172" height="724">
          <g :filter="'url(#' + uid + 'edge)'">
            <use :href="'#' + uid + 'silhouette'" class="wet-edge" fill="white" />
          </g>
        </mask>
        <linearGradient :id="uid + 'skyInk'" x1=".15" y1=".95" x2=".67" y2=".03">
          <stop stop-color="var(--skyBase)" />
          <stop offset=".58" stop-color="var(--mist)" />
          <stop offset="1" stop-color="var(--dusk)" />
        </linearGradient>
        <radialGradient :id="uid + 'flare'">
          <stop stop-color="#fffbe2" />
          <stop offset=".23" stop-color="#ffe9c2" stop-opacity=".9" />
          <stop offset=".55" stop-color="var(--spark)" stop-opacity=".31" />
          <stop offset="1" stop-color="var(--spark)" stop-opacity="0" />
        </radialGradient>
        <linearGradient :id="uid + 'leafTone'" x1="0" y1=".46" x2="1" y2=".3">
          <stop stop-color="var(--sheetLight)" />
          <stop offset=".47" stop-color="var(--leaf)" />
          <stop offset=".93" stop-color="#fff6dc" />
          <stop offset="1" stop-color="var(--spark)" />
        </linearGradient>
        <path :id="uid + 'glint'" d="M0-32Q2-3 23 0Q2 2 0 32Q-2 3-23 0Q-2-3 0-32" />
        <g :id="uid + 'leaflet'" stroke="var(--ridge)" stroke-width="1.4">
          <path d="M-33 7Q-21 13-14-17Q5-29 40-4Q24-9 20 17Q-6 5-33 7" fill="var(--leaf)" />
          <path d="M-14-17Q-19 5-25 7L-32-8Z" fill="var(--ridge)" />
          <path d="M-7-10Q8-10 25-4M-6-5Q8-5 19 0M-7 0L5 2" opacity=".58" fill="none" />
        </g>
        <g :id="uid + 'folio'">
          <path
            d="M0 6Q-26 19-59 2L-374-21L-287-135Q-85-129 0-89Z"
            fill="var(--spine)"
            stroke="var(--spine)"
            stroke-width="7"
          />
          <path d="M0-5Q-28 6-48-5L-360-29L-282-145L0-98Z" fill="var(--spark)" />
          <path
            d="M0-6Q-35-25-99-21L-350-36L-345-74L-276-148Q-78-145 0-100Z"
            fill="var(--leaf)"
            stroke="var(--spine)"
            stroke-width="4"
          />
          <path
            d="M0-10Q-39-32-139-29L-343-43M-341-50L-211-44M-193-43Q-92-46-40-32M-328-57L-106-50"
            fill="none"
            stroke="var(--ridge)"
            stroke-width="2"
          />
          <path
            d="M0-13Q-34-46-146-49L-356-76L-276-162Q-28-154 0-104Z"
            :fill="'url(#' + uid + 'leafTone)'"
            stroke="var(--spine)"
            stroke-width="3"
          />
          <path d="M-6-18Q-84-75-329-85L-269-173Q-57-161 0-104" fill="var(--ridge)" opacity=".5" />
          <path
            d="M0-15Q-23-61-168-77Q-299-91-328-121L-256-191Q-208-172-113-164Q-30-160 0-104Z"
            :fill="'url(#' + uid + 'leafTone)'"
            stroke="var(--ridge)"
            stroke-width="3"
          />
          <path d="M-309-113Q-179-84-114-83Q-28-72-2-18Q-37-79-139-70Z" fill="var(--spine)" opacity=".31" />
          <path
            d="M0-15Q-38-80-167-98Q-241-111-284-169L-228-219Q-176-177-112-166Q-32-153 0-104Z"
            :fill="'url(#' + uid + 'leafTone)'"
            stroke="var(--ridge)"
            stroke-width="2.7"
          />
          <path
            d="M-2-18Q-39-105-181-128L-284-169Q-236-95-145-92Q-33-70-2-18"
            fill="var(--ridge)"
            opacity=".23"
          />
          <path
            d="M0-16Q-21-95-126-134Q-199-160-226-209L-172-245Q-120-198-82-191Q-21-166 0-108Z"
            :fill="'url(#' + uid + 'leafTone)'"
            stroke="var(--ridge)"
            stroke-width="2.3"
          />
          <path
            d="M-211-205Q-171-166-104-144M-157-218Q-109-188-79-181M-144-201L-99-178M-137-173L-88-154M-169-174L-137-160M-84-150Q-46-132-23-98M-65-121Q-47-111-29-88"
            stroke="var(--spine)"
            stroke-width="2.2"
            fill="none"
            opacity=".38"
          />
        </g>
        <g :id="uid + 'firstLight'">
          <g :mask="'url(#' + uid + 'coastline)'">
            <path :fill="'url(#' + uid + 'skyInk)'" d="M0 0H2172V724H0Z" />
            <g :filter="'url(#' + uid + 'edge)'">
              <path
                fill="var(--cloud)"
                opacity=".48"
                d="M278 420L831 215L1077 261L930 270L1266 353L859 303ZM1324 334L2015 129L2250 170L1791 229L1941 236Z"
              />
              <path
                fill="var(--ridge)"
                opacity=".28"
                d="M267 427L527 314L662 353L881 297L1123 383L1453 413L1681 292L1697 315L1932 181L2130 265L2200 222V641H212Z"
              />
              <path
                fill="var(--ridge)"
                opacity=".56"
                d="M339 475L563 348L799 403L953 353L1192 455L1303 442L1465 495L1706 330L1752 363L1979 253L2190 354V612H307Z"
              />
              <path
                fill="var(--spine)"
                opacity=".84"
                d="M283 530L543 444L640 465L951 400L1309 482L1612 445L1814 404L1917 362L1991 368L2198 268V666H300Z"
              />
              <path
                fill="var(--mist)"
                opacity=".64"
                d="M400 487L832 469L641 498L1289 484L1902 447L1715 501L2133 425L1847 529L2250 527V700H400Z"
              />
            </g>
            <g stroke="var(--leaf)" fill="none" opacity=".8">
              <path
                d="M454 414Q1290 89 1986 375M854 508Q1669 201 1821 79M1078 143Q1596 459 2125 296"
                stroke-width="1.7"
              />
              <path stroke-width="3" stroke-dasharray="2 11" d="M627 343Q1471 111 1979 380" />
            </g>
            <ellipse cx="1330" cy="391" rx="461" ry="351" :fill="'url(#' + uid + 'flare)'" />
            <ellipse
              cx="1318"
              cy="572"
              rx="409"
              ry="25"
              fill="var(--spine)"
              opacity=".48"
              :filter="'url(#' + uid + 'dry)'"
            />
            <g transform="translate(1310 572)" :filter="'url(#' + uid + 'bleed)'">
              <use :href="'#' + uid + 'folio'" />
              <use :href="'#' + uid + 'folio'" transform="scale(-1 1)" />
              <path
                d="M-172-76Q-120-20-201 38L-171 35L-163 54Q-74-39-172-76"
                fill="var(--spark)"
                stroke="var(--spine)"
                stroke-width="2"
              />
              <path
                d="M1-14Q34-123 91-146Q162-183 160-262L97-267C136-168 10-199 1-14Z"
                :fill="'url(#' + uid + 'leafTone)'"
                stroke="var(--ridge)"
                stroke-width="2"
              />
            </g>
            <ellipse cx="1310" cy="413" rx="136" ry="137" :fill="'url(#' + uid + 'flare)'" />
            <path d="M1309 541Q1297 401 1301 359Q1329 410 1309 541" fill="#fff3cd" />
            <g fill="var(--leaf)">
              <use :href="'#' + uid + 'glint'" transform="translate(865 307) scale(.68)" />
              <use :href="'#' + uid + 'glint'" transform="translate(1896 241) scale(.9)" />
              <use :href="'#' + uid + 'glint'" transform="translate(1740 351) scale(.54)" />
              <use :href="'#' + uid + 'glint'" transform="translate(1138 161) scale(.49)" />
            </g>
            <path
              d="M0 0H2172V724H0Z"
              fill="white"
              :filter="'url(#' + uid + 'papergrain)'"
              style="mix-blend-mode: soft-light"
              opacity=".87"
            />
          </g>
          <g :filter="'url(#' + uid + 'bleed)'">
            <use :href="'#' + uid + 'leaflet'" transform="translate(1055 254) rotate(35) scale(1.49)" />
            <use :href="'#' + uid + 'leaflet'" transform="translate(928 179) rotate(4) scale(.92)" />
            <use :href="'#' + uid + 'leaflet'" transform="translate(790 228) rotate(-27) scale(.61)" />
            <use :href="'#' + uid + 'leaflet'" transform="translate(1615 260) rotate(-34) scale(1.43)" />
            <use :href="'#' + uid + 'leaflet'" transform="translate(1743 151) rotate(-10) scale(.82)" />
            <use :href="'#' + uid + 'leaflet'" transform="translate(1871 120) rotate(32) scale(.54)" />
          </g>
        </g>
        <filter
          :id="uid + 'quillPaint'"
          x="-20%"
          y="-20%"
          width="140%"
          height="140%"
          color-interpolation-filters="sRGB"
        >
          <feTurbulence type="fractalNoise" baseFrequency=".054 .08" numOctaves="4" seed="9" result="dust" />
          <feDisplacementMap
            in="SourceGraphic"
            in2="dust"
            scale="17"
            xChannelSelector="R"
            yChannelSelector="G"
            result="brush"
          />
          <feColorMatrix
            in="dust"
            type="matrix"
            values="0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 2 0 1 0 -.63"
            result="holes"
          />
          <feComposite in="brush" in2="holes" operator="in" />
        </filter>
      </defs>

      <g :filter="'url(#' + uid + 'edge)'" class="bleeding">
        <use
          class="bloom"
          :href="'#' + uid + 'silhouette'"
          fill="var(--ridge)"
        />
        <use
          class="bloom second"
          :href="'#' + uid + 'silhouette'"
          fill="var(--spark)"
        />
      </g>
      <use :href="'#' + uid + 'firstLight'" />
      <g :key="flash" class="paint">
        <g class="brush" :filter="'url(#' + uid + 'quillPaint)'">
          <path
            class="band band-0"
            d="M 292.4 744.2 C 295.8 741.0, 291.9 715.6, 291.9 709.2 C 291.9 668.1, 301.1 627.6, 314.2 588.8 C 322.1 565.5, 333.5 543.3, 345.0 521.7 C 406.7 405.7, 503.2 323.3, 620.6 266.6 C 647.7 253.5, 675.7 242.2, 703.9 231.6 C 714.3 227.7, 732.7 223.6, 741.4 218.0 C 749.8 196.7, 757.3 174.9, 765.7 153.5 C 769.0 145.3, 771.8 136.9, 774.8 128.6 C 777.1 122.5, 780.6 116.2, 781.2 109.7 C 774.6 110.2, 767.9 113.6, 761.5 115.5 C 733.7 123.3, 706.4 133.2, 679.4 143.2 C 617.5 166.3, 556.1 196.4, 502.3 234.9 C 387.6 317.0, 295.1 438.2, 275.8 580.6 C 269.7 625.8, 271.2 671.7, 283.3 715.7 C 285.9 725.2, 288.4 735.2, 292.4 744.2 Z"
          />
          <path
            class="band band-1"
            d="M 302.1 717.4 C 303.6 718.5, 305.0 719.6, 306.4 720.8 C 311.6 695.1, 321.8 670.5, 332.7 646.7 C 385.1 532.0, 487.2 434.8, 597.7 376.0 C 622.2 363.0, 647.3 351.0, 672.9 340.4 C 682.5 336.4, 692.1 332.2, 701.9 328.4 C 707.2 326.3, 714.9 324.7, 719.3 321.0 C 722.2 318.5, 747.3 253.9, 747.4 248.7 C 739.1 250.4, 731.0 254.6, 723.1 257.6 C 702.3 265.4, 681.7 273.4, 661.4 282.4 C 509.5 349.5, 379.8 470.3, 322.5 628.4 C 314.7 649.9, 309.5 672.0, 305.0 694.5 C 303.6 701.5, 300.9 710.3, 302.1 717.4 Z"
          />
          <path
            class="band band-2"
            d="M 313.0 726.9 C 320.2 715.2, 325.5 702.0, 332.4 690.0 C 348.0 663.0, 366.7 636.8, 387.9 613.9 C 456.7 539.7, 558.8 466.2, 662.7 458.4 C 689.6 456.4, 717.3 458.0, 741.6 471.0 C 768.6 485.3, 787.8 507.8, 795.6 537.7 C 812.0 600.8, 783.7 666.5, 750.4 719.0 C 738.5 737.8, 725.1 755.5, 710.3 772.1 C 702.4 781.0, 693.5 789.1, 685.9 798.1 C 695.7 793.3, 706.2 781.3, 714.1 773.5 C 759.8 728.6, 795.6 676.4, 819.7 616.9 C 839.4 568.4, 847.9 506.8, 820.8 459.3 C 800.1 423.0, 767.5 405.0, 726.8 399.0 C 697.3 394.6, 668.2 397.8, 639.4 405.0 C 521.5 434.1, 408.5 536.4, 351.5 641.8 C 339.2 664.5, 328.0 687.4, 318.4 711.2 C 316.6 715.7, 312.8 722.1, 313.0 726.9 Z"
          />
          <path
            class="burst"
            d="M 222.4 614.0 C 222.6 622.0, 227.0 630.9, 229.2 638.6 C 234.8 658.2, 265.1 749.2, 254.4 763.0 C 246.4 760.3, 240.9 751.7, 233.8 747.4 C 237.6 756.0, 248.2 761.2, 250.4 770.8 C 248.5 771.7, 246.8 772.1, 244.6 771.9 C 232.8 770.9, 220.8 766.4, 209.5 763.2 C 197.4 759.8, 184.6 757.1, 172.3 754.8 C 165.2 753.5, 157.6 752.9, 150.3 752.3 C 156.7 756.0, 165.3 757.0, 172.3 759.1 C 183.2 762.4, 230.2 777.6, 235.4 784.7 C 229.6 795.4, 123.4 826.3, 104.8 832.3 C 114.0 832.8, 128.6 828.1, 138.0 826.3 C 158.9 822.4, 228.4 809.7, 244.2 823.1 C 246.5 840.7, 205.7 881.0, 194.8 896.0 C 209.7 886.1, 255.8 835.4, 274.1 847.6 C 273.9 852.6, 271.0 857.1, 270.6 862.0 C 273.1 858.4, 274.4 854.0, 277.6 851.0 C 291.1 860.7, 305.8 939.5, 310.3 959.1 C 311.8 965.6, 312.1 974.0, 315.0 979.9 C 315.8 975.4, 315.0 970.5, 314.8 966.0 C 314.5 954.3, 313.8 942.6, 313.2 930.9 C 312.2 912.7, 310.7 848.3, 322.6 836.3 C 339.5 837.1, 373.0 865.6, 387.7 876.0 C 391.5 878.7, 394.8 882.0, 399.0 884.1 C 388.1 871.6, 341.7 832.4, 342.4 817.8 C 344.1 817.2, 345.6 816.9, 347.5 817.2 C 353.6 818.1, 359.6 820.7, 365.4 822.6 C 379.6 827.2, 394.4 832.3, 409.2 833.9 C 398.8 828.3, 355.2 812.1, 351.7 803.1 C 363.5 782.9, 480.7 771.4, 507.6 764.3 C 498.6 762.8, 488.4 765.3, 479.3 765.9 C 459.2 767.2, 359.0 777.1, 347.7 768.0 C 349.5 760.8, 365.9 755.7, 370.9 749.1 C 363.2 751.9, 350.0 763.1, 342.2 761.8 C 339.5 748.0, 381.7 700.2, 387.6 683.4 C 382.8 686.8, 379.3 692.0, 375.3 696.3 C 363.4 709.0, 321.5 755.8, 303.4 748.3 C 302.3 741.6, 303.4 735.0, 304.4 728.4 C 304.9 725.2, 306.1 722.6, 305.5 719.4 C 304.2 718.3, 302.8 717.0, 301.3 716.2 C 300.0 723.5, 301.8 734.1, 297.6 740.4 C 294.0 740.0, 294.4 740.7, 292.7 743.8 C 291.9 742.1, 291.5 740.2, 290.5 738.5 C 287.4 740.0, 285.6 737.3, 283.9 734.9 C 263.2 707.2, 250.2 673.7, 235.5 642.7 C 231.1 633.3, 228.1 622.6, 222.4 614.0 Z"
          />
          <path
            class="core"
            d="M 268.2 739.9 C 270.1 740.8, 270.4 743.3, 271.5 745.1 C 276.8 755.0, 285.9 775.4, 299.7 774.2 C 306.2 773.6, 310.3 769.4, 316.3 767.5 C 315.8 772.1, 312.4 775.8, 310.9 780.2 C 315.0 785.8, 324.3 786.8, 330.7 786.8 C 333.1 786.8, 335.1 786.0, 337.2 787.2 C 334.8 790.7, 328.3 790.7, 324.6 792.5 C 321.7 793.8, 319.0 795.5, 316.7 797.6 C 316.7 799.7, 317.3 801.5, 317.4 803.5 C 315.0 804.7, 312.6 804.5, 310.2 806.1 C 310.5 807.7, 310.8 809.2, 310.9 810.9 C 309.5 811.2, 308.3 811.1, 306.9 811.1 C 307.4 812.7, 307.7 813.6, 307.4 815.3 C 305.9 815.4, 304.4 815.2, 303.0 815.2 C 294.1 821.8, 301.6 851.7, 298.1 855.0 C 295.8 853.1, 295.7 848.9, 295.0 846.0 C 292.6 835.7, 290.4 822.4, 282.1 815.2 C 277.8 814.7, 275.1 818.2, 271.2 818.0 C 270.9 815.0, 273.3 812.3, 273.9 809.2 C 267.3 804.6, 258.6 803.4, 250.7 803.5 C 248.7 803.6, 246.6 804.3, 244.6 804.1 C 243.6 803.9, 243.5 803.4, 242.9 802.7 C 244.8 800.7, 248.5 800.4, 251.1 799.5 C 257.9 797.2, 267.8 793.6, 268.8 785.6 C 278.5 779.0, 270.0 753.6, 268.9 744.0 C 268.7 742.2, 267.8 741.8, 268.2 739.9 Z"
          />
          <path
            class="core-mark"
            fill-rule="evenodd"
            d="M 280.4 795.4 C 284.5 798.7, 288.9 802.1, 293.0 805.5 C 296.1 801.6, 301.7 796.2, 303.4 791.7 C 301.3 789.8, 291.8 782.5, 289.5 782.0 C 286.9 784.2, 281.0 792.1, 280.4 795.4 Z"
          />
          <path
            class="diamond diamond-0"
            d="M 836.0 167.0 C 829.1 168.5, 822.5 171.6, 815.8 173.9 C 805.9 177.3, 795.5 180.2, 786.0 184.5 C 780.8 192.7, 778.5 204.0, 775.1 213.1 C 772.8 219.5, 769.5 225.8, 768.3 232.5 C 773.6 231.7, 815.9 216.7, 818.7 214.0 C 822.0 211.0, 836.1 171.7, 836.0 167.0 Z"
          />
          <path
            class="diamond diamond-1"
            d="M 745.8 311.6 C 756.0 309.1, 767.6 305.2, 777.0 300.4 C 781.6 291.9, 785.3 281.1, 787.2 271.6 C 782.4 272.4, 760.0 279.6, 757.4 282.6 C 752.0 288.6, 748.4 303.8, 745.8 311.6 Z"
          />
        </g>
        <circle
          v-for="i in 54"
          :key="i"
          :cx="770 + ((i * 267) % 1181)"
          :cy="166 + ((i * 149) % 235)"
          :r="(i % 5) * 0.72 + 1.7"
          :style="{ '--i': i }"
          :fill="i % 3 ? 'var(--leaf)' : 'var(--spark)'"
        />
      </g>
    </svg>
    <button type="button" :aria-label="label || $t('paper.ignite')" @click="flash++"></button>
  </div>
</template>
<style scoped>
.book {
  --leaf: color-mix(in oklab, var(--spark-primary) 10%, #fff);
  --sheetLight: color-mix(in oklab, var(--spark-primary) 25%, var(--leaf));
  --mist: color-mix(in oklab, var(--wash) 70%, var(--spark-primary));
  --dusk: var(--ink);
  --spark: color-mix(in oklab, var(--spark-primary) 76%, var(--ink));
  --spine: var(--ink);
  --cloud: var(--paper);
  --ridge: var(--spark-primary);
  --skyBase: var(--paper);
  position: relative;
  pointer-events: none;
}
.dark .book {
  --spine: var(--paper);
  --dusk: var(--paper);
  --mist: var(--wash);
  --skyBase: var(--wash);
  --ridge: color-mix(in oklab, var(--spark-primary) 65%, var(--paper));
}
/* 纸纹固定，墨线在纹理下缓慢移动，避免整幅书页跟着缩放。 */
.wet-edge {
  transform-origin: 1290px 351px;
  animation: absorb 10s ease-in-out infinite alternate;
}
@keyframes absorb {
  0% { transform: translate(-5px, 2px) scale(0.986, 1.014); }
  34% { transform: translate(6px, -3px) skewY(-0.48deg) scale(1.008, 0.982); }
  70% { transform: translate(-4px, 7px) skewY(0.3deg) scale(0.992, 1.016); }
  100% { transform: translate(4px, -4px) scale(1.012, 1.01); }
}
.bleeding {
  opacity: 0.52;
}
.bloom {
  transform-origin: 1300px 380px;
  animation: seep 11s ease-in-out infinite alternate;
}
.second {
  animation-delay: -4s;
  animation-duration: 9s;
  opacity: 0.48;
}
@keyframes seep {
  0% {
    transform: translate(7px, 11px) scale(0.96, 1.03);
    opacity: 0.32;
  }
  39% {
    transform: translate(9px, -11px) scale(1.03, 1.08);
    opacity: 0.55;
  }
  73% {
    transform: translate(-19px, 8px) scale(1, 1.04);
    opacity: 0.22;
  }
  100% {
    transform: translate(-23px, -9px) scale(1.04, 1.09);
    opacity: 0.39;
  }
}
.book svg {
  width: 100%;
  height: 100%;
  display: block;
}
.book button {
  position: absolute;
  left: 49%;
  top: 17%;
  width: 16%;
  height: 46%;
  pointer-events: auto;
  cursor: pointer;
  border-radius: 50%;
  background: none;
}
.brush {
  transform: translate(1229px, 113px) scale(0.32);
  fill: var(--ink);
}
.paint {
  transform-origin: 1310px 365px;
  animation: kindle 0.82s var(--ease-paper);
}
.paint circle {
  animation: flicker 5s infinite;
  animation-delay: calc(-0.26s * var(--i));
}
@keyframes kindle {
  from {
    transform: scale(0.2) rotate(-15deg);
    opacity: 0;
  }
  70% {
    transform: scale(1.08);
  }
}
@keyframes flicker {
  0% {
    opacity: 0;
    transform: translate(-15px, 44px);
  }
  38% {
    opacity: 1;
  }
  100% {
    opacity: 0;
    transform: translate(25px, -59px);
  }
}
.band:nth-child(3n) {
  fill: var(--spark-primary);
}
.band:nth-child(4n) {
  opacity: 0.77;
}
.dark .brush {
  fill: color-mix(in oklab, var(--spark-primary), var(--paper) 61%);
}
.dark .band:nth-child(3n) {
  fill: color-mix(in oklab, var(--spark-primary), var(--paper) 41%);
}
@media (prefers-reduced-motion: reduce) {
  .paint,
  .paint circle,
  .wet-edge,
  .bloom {
    animation: none;
  }
}
</style>
