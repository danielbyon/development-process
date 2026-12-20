"""Behavioral regressions for autonomous orchestration and release transition."""
from __future__ import annotations

import base64
import io
import importlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
release = importlib.import_module("native_skill_release")

from test_native_skill_release import (
    ControlledGitHub, GitFixture, _native_attestation_evidence,
)


REPOSITORY = "danielbyon/development-process"
ISSUE_82_MERGE = "c9d72640b46be1c57b1c3fea7804a78c8f5e1099"
ISSUE_83_MERGE = "9f0f5e079d9018275a1f07f649f5a5e3d75887e8"
ISSUE_84_MERGE = "07e4446c4fbc171f9385b2697d8f4b657437bc05"
V112_TARGET = "fb16e80f8ae6df43ec42aada3bc0b98ac8d6b56f"
SUPPORTED_HOSTS = {"ChatGPT Workspace", "Codex"}
V2_ONLY_FIELDS = {
    "source_inventory", "candidate_inventory", "base_inventory", "bridge_inventory",
    "threat_model_blob", "compatibility_reference", "compatibility_reference_evidence",
    "compatibility_baseline", "compatibility_baseline_evidence",
}

# Captured from the repository's immutable historical GitHub records. Keeping the
# payloads here makes the transport checks independent of network availability.
HISTORICAL_TRANSPORT_B85 = (
    "c-rk;>2e%La(<QaFxDm+(=&Y^LqRqcBt^!0MH&DluL&7b-CaG?i=OG(J^;d6Md%&uKaQ|}`#t<9dJ<=5RrLXY;83DAYzJet68fmD"
    "tgJk~%*vkcC%d*N&MWb!R@6;BS-kyz67yP27T-@Qkxdqp4bQie>7-tBxQIi~6HX}XEb_d>OgtwGeb@8@KMCW+PF**3x#^jcAEuMI"
    "Os`?cvB+xnAhgc5XWIu4*h#zD@ah_`PS<(O^3ARg8?kL_)~p5NyIoaYij=*q>sH`6b}TOQIxn}(X1lV;lWU{g7T2s!%AJ@You_%0"
    "vHC(Z$$D|NHP|vOlY0L8_|?&~latvdT~68ZtG|DBa&mb52YJc2DdVheccQ9Anr~Mu6$wp(<4@O>5G>8>rpn{C0cK7v@}j6|7%-Vv"
    "FuB<BDldUX-iR7UeOp!+Sy5iGEPvOum7uqia@$lqX;_2OMP^U(cm0}qgX`Mys;Pl<YsQ|!q`*#_*K79sqt~n!)upIdk!K>gP71*`"
    "e9Kofc8bKaeAQNx%BD>7EKlg-<}=_Rzf?~YTZ5-CLpKrxYR}kfQEl>u@wQo)RsJs^0r<1rz#9pT7w>kk5%9*g+!`RLs@=f^Vl>ZH"
    "-mGDz8;~z=#Ap%_VpX=QHSKu5ZNxT(DPC2{8l(hFl@)Th6^Y`=nSl~CpocIq36s|s?B&yWRhA%z9Wq<v=G9XY7zohFw{^p}iI}pO"
    "Cl`395-Z%%Yqk5xsW2{cam98O@CclV`U%Ll$jS<sX21lHg*5|L>6m>WeO<G5D{qPvSafIXFiFI&LC%x5s$hp$QPz#o?owQTl>^T>"
    "bGxlX!BML;M=+#?x05yBu8@aHuJw`^c`7F?GZGc9`)_JiUTue4BgX*`-i-ZDh}~cpkW`h68pHxhhHPY2xf!Vny>hMTHP=s29He%d"
    "zu{{|4tfD%PQ@J$!E)DmocC%5gc{K8c_sSoWOxCByJj)0I_1b7@b2Rlqv&!_a%tvMwgLgx9Jfpw;Iy+l_*0pgoQcefU9D-f<R7gX"
    "91JKEth8Xe9M$8gGIM6xQ}*BgWm!}9k4c$|TNZ-i7Vo4r0?UN}pNI=gL|xCMD|^76o7PW1{_Ator6Gq$cy)MWoA~_C><E_$#>)Q8"
    "UTT9E1DEh;c*!sf`aix8)Sdv50EmPz=1s3BpypCXYL=E@a}8S|ZBWEEL57}?rZK5$;HJp=z>-iONzdv$Z9xX8gHK>Q3O0u8PF0g@"
    "wrW8^fI%?GnqfG|!764<ab_cD{*>YBfVXd}62#JP>J(&!jGzw~nd23`2&M#zP@n==D*-0Uiw4*yvk<$o&S8_T!JwxD^OFY3&_Ji)"
    "Bgh!WeoJi>`T{9aFk-x4v$!ae3!JqQ7`=v;su$$of-E0oZ3VEP6Di27E$%lvX={pZjnN7;mB+9&p23m^#;rDk#9acF%77ICOGEO="
    ";NW^7cvhE%fFK9L02WHnJw>lufQt)oaYroFmc!dNuT%wOQ@0y|vw_=2k&VoMVE6;SaaCbhV=YWPb{1{X@gVixLlz>Gqe;v}$jl&a"
    "^fYnmyW;^kX|d*)d082VJ<>tELl;u1eVwvbS6fkOx57jXhOGz;U5vyBs96=7@3eEfAk<5;2jzj#Q0UK2F<=3>D9eLY94Rj@y%E@2"
    "mGMMK6mS<fsD$JKU0C{L=z9Rbq+nzc5}?<im$jcwpL7mJ>y>ub#1+A&XNtrbA(Z9oKb*dJ_4Uc&^JlLQPhT8ZY<CSJ-#X0Lz)JH5"
    "{UI_*t7As39Hg<MKhCcdRyo(sXtuj%#^sXz^y9xV2dMG7rm*(QrvfVnJ3ikP?JD06r?K2$VVWBE;#`SyG@EIE%IS7hjwtpVx9dFP"
    "a0e{)idX4qPJcAzDo2U{RbM<ieEQGyZ)O;PE|LrR{@~@8fQWVoi$MP>!BYi!%eG2TO9-}rcOr5pFAfdc^8xl|PUuHg$dfd1+$1n<"
    "&lHvy*`^m-UKrR37gp?Af$Lhf?^(VnVke44;@ZMYtUz)B{wm)ZgsvgRZV?@W#h<SAydaJgTrs+qs@*ENfO9!|Nt{2=tGXG$#iN(>"
    "+S>=7X}hlHN2cq1_i)`byLvI7gG|<KJWI;WJmuS56!CSrou}eb6y**BrlDf)oJ$`t2V(VnK<kkb8{;c99rSk_#IDQ8@?m+t=_Oti"
    "fE>)wvR%iqv(St(E)pS<EVe_j#PE_7Eu{f+Fj%!gq8&JA0*yrh9=WZCQA?YW$^=LTM}R1fc??iUSv0T*VF;G80-HyiA`k<EzkhuU"
    "P^wO<d?(#5ua%=uDR7Jk)osyWj7SQeZ%9uh3OOplPf2X0*PfVOBob>Wy~Sag;<VtpM)XLDmYBWSrepdZ2m%09vX)T|SZ+#!#scLJ"
    "8@#_nrMe_NUn4!$8`Z3NGnxR_wlwX~i~K0fEH{POVmk=K$Z|Z_b<)7bcca*fLN9@9H}Oo@vN&8NS(1v-^wZ@`W^h8K3KHGPxS;^&"
    "HSWc&91&v9R)Cu@k&SjM13iR=7rh(TIbuES9QFpFI&2qLX%+lclq(qvdKxzkdLS6J3mJ08N??GX6DVSrU?KwGxUqmBC79ckpq8*z"
    "hzbS@nsJOfXo&;!#GL>sC&()*7f(}Et!8M=1gZ#gNi~x}lF~O&L8-vVQs)e$nQws!z*+EbsrlLtOQqUU7Z<&O=vY&;hmQ4V%B0I?"
    "GBU7-mJ9dDe|OS-2wwY<6s>Z&2H`n$xQ24L@RASjSiS@L3gVv)9Bt=a2cGq-ym`^agqIL1zD4JRzR3ecwoEtp6uwE*dUR7JQYWQk"
    "q!>Zo>pRTy?E|#S$o1{O{W%<AQD+|75AeULwj(JUJ>5s75p^3&kB3YS`Rlw$6sDOSrNZQH7I>i>fW{|5<k^-V05OakpklUZ`-Wv3"
    "fJV)5VOa~uXKzlAR2~SK8alz{(Tl^czj}6Ze*Eko-aI=wefAW5#Y+em^@S||G*{&)E9vq*bVe#K){tDrDDcYZ1{751qDIX#(Lg>!"
    "@JW_(K<g<h1zm+#sk*R{B_~WCfHJ=<^HhOv3Ih`Q88_-A17nj!q)i%xmN7b@mV@GggSfy%962S|V<;O_;F^PUk-`q^0~*ctVSWsa"
    "2{waKB4}25ka0JEl=dL|GQOaQRK7CcT$zG&k-P#&UumU#(8mH51M2t1fF*?|g-2B3f`K!^0#&M$AyWB_G+fR=D*tuK`ce$mxH_;u"
    "l^Kz=ec0NHcR>*@WL~JE9y?aAb+sHN0_Eamc~R&rQV~rxme)A@(wf2lP<@wP?0SwF`K}i_ejJ3J?S&psJ>LmT2tHvXAS`*73~sP4"
    "u(Wz7BzYy}v;-lb<5dg^+T^Z^(2$m+;>g!!B@t7G3d>(upqNRH>^{NlD>o%6(xC36B_+Mj3<Zng?1g)?c({*zRmO?_TbGqc-oF=+"
    "xwEHutHN84A3rV2YVr6nJH0B6D}FtbcYj-eZ)V4ki?=mC)m71%-VwC}JOie{0JD~ArIf{scOq$JW{hT_mFSK_4DEVaO3<XMGVGat"
    "troKWFz^^7NlO+$;KbDze`OeQPxG4UCV*XymDr+u;O!wki?6{o#CbA<(DEfHvtbNt+TG)`tt_C{gEHOpW~~(W>U~vO8GVONZtN3a"
    "yY4KI&-!(YYUOe-7b@;6TTsfc(_5-(Dtj5p7pSEo6X0=R5p{V}p|z*GrOOh09)knlfL)wT`Vz(21pUg{gfi#Bvf)0?tX00gUq-h|"
    "nbY^w$&u!b8n-bln4q}OcT)@mX?;v}nuu>&(D_)`G!S6H+~A(2jlp1Pmqp3bTGym>u~fm5Hy@}9>$3f@wA>Z^z!euIS|%*Jy0}@h"
    "QqI4t6pstn=#W(a1G({Sy8~5_AdE^;wGM{teZf!_)UnK#h^mo`%Rx$#YS}grDXFZ8z7cQ;@xt*^PCS!(qKYy-Ox!{^<wae}8qEL$"
    "tLl`5z_7$S!W=@efg3@jsOv!YFsVz2klz*L(u}?;U299h%wbrYzFiBN-aH?g_9%E%wjLi3K}>}xj9SpAvARek;n84$GC>E40?Ijr"
    "?Lq*oCz&cxt?;y=OkU180?#sgM@%4HVcqV&{I)_o*kK&x0)k%}hTP(|aD;28uH$km6G3JM+;xN(*nXNN0r*Aj3a?Ow)X@iUiwl#q"
    ">e&}_oQ0<24DeZYa5m8hS9(`KwDVoHC&vBTw%MFZByu1DGP)NkGy~!DxZv9hxC1hP%WVl#!(0$hp!8`KJi`pm0BwX6V<o^xV-g21"
    "H&rXnCSQKB%M;wPFTYTDhf0|6{Navh)BwYZvI0-N28Xi%YSqOfpjuZ+O+4tuU0q$x`UQf*G?X+*T%Lm#<1+(?&+5w+&b;4*MZQ`$"
    "zhFihucyp6D=g0gk#7(auG$>EAEr}sf?q~`-pO*#zht-fe@s#$n>ht!u$w(}0@Oh!8>i&~(fo~b_#68<{L|-7aM4r2i`#VIE@~J2"
    "C$#@s>DB-T{NGYA6bHZnLyPe*pkcSBe2<Eq!h5V#kPF`1Q^oElKhm)d;61|vOZE}q?t{QkC6S8`m7+7Qi45fP73K3Yo=a*(tG{pX"
    "yr;CdwDgo?Fxl4y2wXD+-AUUu4m^H*wq@+Gf><g0>Bs-*QO!?3{wIPgxOWp};S&lz1(zs*AyQ2V)FnN#>JB~Ixabaxw&}f?Y$h2x"
    ">L_dctAN7o%(h2t{c*60Jnw5@=&Q9|ZrxO6QHbuqxmHz&9;Vfbvp2H1N^T9?18AxaaSbtzIz^jmR5ZPbz!Wf>Ng!@uGKg#IN$V7P"
    "kj%(aOiFe-crANT6k6ZmX(jPElN)}D0a|ag=Dx2vcjb{0nxLvzJzkq)cd(vrg||CG?iTl&ig*fyO*{B@6IXRu3ag+nYg(v!L*17O"
    "6fzL+FohoM$5a<Cn;amcJ{6oP`w@5A@JHDpnb`9Z;l2S-w<~oeR=_h~70d^R9Vr$3!O0Y(f;L%5S7xUax;r{RXsZdPb}ED&nMs_c"
    "u^)tSkO(J<;F9w!bW&$|8<XwYdW{l$i5(5F)7ZR1<;*Ncj1RDNi`fReE;Ro*|I)HNGmV8G#i{EDrem5ej|0~ZvmiAsI`+xJBy|IL"
    "oJGEshOw1qRw{VRgV0o^^Se);Ms;dDAwr$Ubg=>ytkO!VGUCy-Qp!P#hO$fJw*6Cm-smdxQgbDurIVJsD$I0%@V}|BJl>7_%gm8&"
    "xpweLj=(gnVVPN0aM!SLAEARc53Oi%H;UFovQNR5ThW5hi=`@6<P8|e@>r?~)vKsgNTkarOerXA!H(*+B=s_F6Oqaj2B}-!S>x9w"
    "<qNl~;&?{1rE?l(^Awotx=eEE7m=0DmSv4orBi*GThY=Lwn3qtQ88&y?9}%C<YuK*p6y@Dj*Uhh@bMV3RFdTD<BmFlLC6p*aR1s("
    "Zm^P;&SV`_<z@F3L<bd*`)Z<-=>)f^@7qMfdN(ISHA2hSBs*0uHhPLM2#+#xP=;-wh$CR={d$PKow6Hr-?R`%6g(CM_LqJ)osbC5"
    "rL~+(Qc0A;+pZbAek`oS3t}sAGJ%fCg?}Ys<_XJ;qKO)vp7REV^`{P}R=BXtg>C**|4Mv~E6YJBjvWL}09=&d5=JXT-nQ)~7S&`C"
    "+ORUfRw#o6@_Ug2EmCc`p?V_mc;WuKl<rEpt8@qS+8U?&Fk3%N@9o6hTVQ=B?x8%CN2`+_@?_)`LG`KbCUKl<&jnpZ_bQcH7RLmj"
    "<_3j<hb{nkc09SjHaA#jJ?Qgk8|sTnhltgn?1EZhI+SzT*Cat~D_J?%l^Emzzv6Vd9!POWRTvYPg{oT0={}LZDz5SrSizcPU$`RI"
    "j;nwRRh4|DEos4)1aRy167PQ_*8q2AA)aoY0C$8^WU>Sg_Z9w<Jq&y<+$iFa9r%KWW(*NH^@Aw#?Fe2Gwx0x+7u%0$CYg<4(Q%~|"
    ">-F)1JqT@Cijq?5)()IxvE_@<%t9`}*1+fz*XBIsPMnx=6!IiY{n+y};KcXh3_^dBW|<w@5l^`9d8y@we&{+pbA8L>UgD?3$!|%J"
    "FhQI^jNqx8*jAEyu4$)sVDTV!GTY63-xi5)r-2!M>;$hXKxrgZRPtX@rmxXwm+h!o??i0A!LtRv(mQP}HSqgW3m|>a9g7Obu=%RN"
    "l&0%a*QC~1h}8{V{dt14Fk@7IGbAzNl6v8lxg1DE!#h&F&><e|D~!RgrV`>{U&-LOPK{{BeHCduk|y1E-*KokP?~XH%^D2*_~}6G"
    "A1zQC^wHuRxX<%lbr3o?ZxX6H2k>@ad7cwke(0Dk4IQc6xmKow@6RTnXmZ>cgaLV(r||dL#J5d13hcAV^lXAzY0=W>3;0NN1=Az-"
    "_Gm`D4>F+#dv7}p0x#ayG_FH}^Z<n=x!QMcAS|6tq;!zR;w`K$Zj%eq5FG@xL>bWD1>O0@aM|%4Cvu$7od2<m=TabMV49Xs6Cw1W"
    "iM~<CC4+<xg5c04%VMaKha7bB<_H^!=&sI7=)uuTSn79hS9kW}TKAs>M@swt%g6{e%7Q%7?_^{}zV8NZ^y|y$hk-9c`x&}K*~*Ru"
    "f&&7y3jP~G=ticE%C#^}GYni22p6n4HJvPt?bvc+fLKnD_)#PTY&M6r0Vwq$EB5RFyn%pJfqSl-4rY^vic+l)eoc|Wj2)ssP$*<{"
    "6P*Rv`+-zmD*$J8`#A^kZ+6XrHGV|h<~Uel%<;pf%2z9atuFV!2g}<w2VJ*tn%6u09%lR!rXA;T1-r98K&Ul-+6{)0>w}q;<6PgZ"
    "=XVCmuB2DZt~bSd2!5<v-zgw)4q;zLT@o33GN2siMc!N=RHCi>ug|bs5zy=dFQR@I*|Y$UDd-Q%ZPe$7#O@FKvIKQ2QyaZKS5DE8"
    "xWE|f{V&Yc_KmlrY;B?!G48UO+?~ZmnF#_ngD8zmE3^X-(m^xGd^gI#?+Yglyf6$zcyAWxI`Ge(S)6NyQD|e9rV}QqPKL6%w{h8g"
    "H%jQ7dlI^2T~^|uTHm9E%727v!MT~K`C$;*jvWq?wcEn(wmik{Q0#mlk=t8lcO`O=$7~N@&aqVTPPd<8ab;6>ZEC!0OBiHjDgo4u"
    "^14-nuKMJMJ$(6;E!{ALb(^NYBs_geCtp7^37O;hzhKLKal$Xozx0IrBDtkX88m8B`IqzLMqY44C9>mo%a%iIwH)SY^6+Cpb;Fxl"
    "D(4v-tyE=8vi$1h>5DhNJwJW*yJugs-VZLHFcl%XgAb<NF<TCt1Z<l8&<M9q`t;=^+2<kmoYS`rD*0WlyWE?!<XV>!QFHEhEV@;V"
    "H*DYiSEnGB{9e!yMZU_ZMv(K>w!~t>!}^izPVR5@ZFR^tiGbc{x2dR#YiifzV5;xS^=>73M?;5CLd0Hvnf3ny_b+J|yiJ9+#Kouy"
    "d{9wQryx{NS<a|gsGiGubv?%(9?|Ry4*BFC>vG$*(`#M8q*R{psMA{nMzVaUH&f=T4czH%UZVHuPywc$&mb?UzuHvapdG!`h3#FJ"
    "tdmcs#T==TBfD5I#Hhdl06TWJw{HVX2ye?p;m8rvWgXOI9oA)^CLstsa63+)5ZI3EguXAQQfQZb1l(mk-ep6;%SMQob!h=E1E7Gs"
    "XIiNfrfzJ34>J>yC4MM`2k6wX99Os^@`ac1D3$bXWtNi2jYRLpi@Qp`1<9#=);l14fEniSz_uqW$wpyl`7Ui$r;O(^lf--bVlkSU"
    "5>uuMpm0t8PZD~M3zXvqke3+K_i`o0Ay%dVcVOLq<{xOdG#d4w3wJb_uOwMjrI8dV0?PXzkw3F8PewMm?LyGAy}%2EV}g<RW(v2$"
    ")QrtAN?aaU5EWtE4<Epb%7Q;VUffq7$9Pe*(}9rpKt&TWH5U+oo5hJ0SXtzR5PtnANW;vHeJ^mG0A%Rh4;8(IXMQ56=zb6?s-+QB"
    "#KrvzP!VLMzfF)o#UTOT<HyI(4xj#E(L=eu`xm^=QXRxB)sa6>ukjSqP+j-fq`ju2s;#)H>3P1z2;O&Cms?0$@cVQu%@5DHf!^CA"
    "?27s6$A7Pf{f7y!AcRw6raHO%)ZeLCZeRwUWj>PekG5E~DZ~8hvXCf6e_()%R<_=q@^xM3z2nA}(rJDwiiR`!`wq40_3e(nyCZM>"
    "7@3Zs329CHk1cKP`=-a;I8MRGnLG+(*A5b2L{XSoP7t|v6!0vK6I%!i0!_eq<d~5e1;P(pZ`rqPmRUxJnz9*F|N1}|h7oPh2ZVjN"
    "kq5N;Q;xTTlhW?@Q=0A*ICLJLd~ZB23L#f~B-<3;QWCxGzi9h4=JTz{dc*+#;b#MgWU+?>G!pC}-_WYbZWgTGiK0MU2q9(s{eZ;H"
    "qmOYQJd&jAoW8G-2TrmDYf7IZbsu2p&ufg~SD~;2mHIe+gGi|=V{8W3JrJO3qQKuvA*k4OJ#@dH(!Hm<q<ex=>s8$Yb2a?*UUu8x"
    "v!4FfD+awm1zCsIsKEz+{F3M3x+M};SZ~xRuiADnEd~ICRz629HP*ZWGoh~nbuUdVdv`RpRcCkIk5H)QY3%G$$8ueFk30&egLORD"
    "21JfuLDI*U5@-+c`uOY2{t*4fQF%W6_5w_xlA!favoo+J!acBR{P_r~N0P6lGNnSYXM6wd5sgxi?riV#@o^1(??VTw@Ap3IT*{DW"
    "XtC2f<>1qWbI34u(z)M$QM;V;B=0KB>QRTy|9=;ur}AW@Q#X1<NudN{iTrxuE-YeN3nxM>f*7DLOv5#X>hrcLV2BnD-{rG`farVj"
    "4~a?kT!Du~ydgUQ@8x6fMuYFB8Ul|%2c2Uck9z9*rn|P5pUV$>Ai#U-`mQc4U2lqyDiHKNdf%>j^EWj+(zR9m()|_wj*9j$*dO^x"
    "dNQz6@b7wo;4*%8@H*Sd&)}ZJrQ#h#{`m3YXOJXCti)WFE@rb?e^UJUi23so^XDVx&qvIkkC;CnF@HW{{(QtdK4J#!M;*tLMaGL-"
    "NJQF~H7DJXz+{16piL)~0~4Wc2rNL?3%eqhtb3|59w-t#+t;_F@%;~~Siu|"
)


HISTORICAL_API_B85 = (
    "c-rk<33J=VlKv}Lre5v7#1wHK+||CwNAg_HwtVGS$0^nT7*Mc40Kp-JQR%;L&w-2LDFU*SH%XO64lzBAIeNOk>F&81d8j~9GM{})+|l%A<XvFz"
    "a+a0xtjwa(baYV^X+E7yP#T`h!{VZJPrPI?$#9zF6CcGPj@)GuPkelZqa<D6xEQBd;^91>P+DW4l}{AI&@5HcHQO{tk48Wujc|ee87iO=RaVWh"
    "qK*~&y<$&wW2!nI=u@#5m3f%N@JwEMgeWP_FxpgApK3O#dV!HYb2Ais7o_fG7)9d@M;PUJ!ryp&rJN`y>e!GqQ_~d7vgN8`eu1EttoWMk>#ic}"
    "NcM2xnKs5ofDBF1bgW~?#D<3)pVTTA(MpH4I%`KaA+LZ}%qO&?C^wd2LVrzQNLD*8^heWn(W6m>TpZ=2=`W+wE#smbN6<NWG5Yn<C`Jnm9Q}x*"
    "(1$_^cv*x6be;72trW%uo@a<OE%{*(0P#5S@r<-Edh&L5dHwYK$Mns=w3qf7{CD}{JbrgRho{KgKtN@YLjNo5JE_#-oE08Ffj0FF<08h{Y@Q`$"
    "N}HEg%J|EF9~S>CUFnQbYAVu>l*xa(C98Gu+FDZcAP~q4lx?1Vy7qxRQ<N|$%|xe#I3)vhvt#-L5q-<_=PbU%g;b^zS+-DCE?k_^;kYMzw~zK<"
    "%h=7<6SC%|q%5T30!#TahCfB<Nei6Ks~Om0Sl!96J}|>S;w%i7QiiWW@`!|DU!sDmwOp$8!I{=}GHndZG#~ue%i;naXgJdc<;<{mbM`C_lFY*r"
    "{CkZuf1Jb->0By#B`$d-Sl^4JT96g*#<09QyLo>e1Mw)5-jVG>x?*CJ%14~y*vGNAZ1HRE;+J*Tfc(~i9sdrJvenD6Ps>}(T05C_24?nc8B6&^"
    "n5M9vSO;Gx*<}zV*RasyA|r1=*Ij!~*aNa{Ol5gLw$mglkQ-qsjmmk*MFgM9n|XHz<z2P*<2{BMe1&<B*E57LokS7NYW~}tEAn>MtDYN}^)w3?"
    "C|iyf2>Lugc`@cfMaofti={;LoDSd0F1}gQ1M>Yk$qQ+dbXLC*{tn%v)z8lM6Ha4A-BGpsa|Zfxe+nwFb;ri3#9O6PK6wt^(KfecRAdmN3#BQw"
    "y`m6^GY$MXSSPaKSq^rPuLP#+2k5Ttqu68F8f)@<*_mqcRH1L{<J`-_v|xRCRu;*EY!b_)%o>>+z!ofpK1NcJkp0*%>8n6>c+I$=1_iU9X7Fo)"
    ">91fHMr2p1jl}wMUWRnPVf;}hNI%mLX_PEUuXVo6_?SRhn0sZOv&Ne*GcpfZEm-!K@MjJZt6UHxD9=lrS07prQd<cA(uvIM0P-!2Ku{zx;U-1!"
    "gIk6XQOMKMjY5xph@x4Be=CXM)cramiXpyUU)pLqE%OUvUEq0`7uj-_BJUE~qD55b(oZm@!Xn9*oi8(Z=@b>-MKe=j_V9vw7PTI#%g6}8JjTBl"
    "IE&G$1$u#_v^}G7T+P>=7As81oPQrTb(ry~nRdM{?^suj3HkErOY_aokFQ_8|KX2UpXR6VV{#pnRSWa|3RXe3Y9P|WoO4{}I3s%#^e*M7oH&l+"
    "{Nw6WuczpC1CtP_-eJNj+)Q9gxkBFZmQJb&x)7c@fJ|Mdt{=wpgX=?`n@IvP7kU7GCCrdXa|k2!`5XENdYe+nc&F0N-#NhSBOg=Jv#@v)&~4!9"
    "`lt3-K3kq&I?E60cP08cz3{(}uG~+T#>@AYbX>DJh{->wu6)Q_Ks{=aV-JIl;?E8q)|Hyosyc`QJWtjgh_4y)7o-OQ6y=z0EE&+=pBS$JgG(m*"
    "?G2?)1}87wS|lIBU8f$<DV8Z&b?2@A9_`r1+Vse?@O4H-7pKK#AnZ&j&K4mRy*XW@d`(YB*BO)Tw0nqjLwsuiSx>|$?7v|EkIxpkKwx*EcAbJK"
    "X=s%cSC(4^WUl>If<aR(JH=E2be~MaC@CsQ-2SQAT{@-pmeMH&Nr2l0d{b!(*d_vvtQOZV$=`ngyb}bj`p!jvyHdLPy|tIL%UhemMUq@@_z5=T"
    "PuS~J%&}L($7Qt=TEEa8rPKOV8NvKSZb*82hQJIcYW86w<Y490a-b#t%hX@NU1gJMS|%tSQyr|`+panQvxsgPnyDzVted8$-yVtm`q2Afls^d8"
    "T5qdV2I@MpRmJqiUVxRc5h!?!OhX$hx~aLcY|4g;|BU$YFd#7)7in2gITFVS7XY9xl`#X2+ogjYG)!8pP$|41_T*?9!|DTJ3gcUU4hv9h>6hC("
    "tMiv%j{tp#J4I<36GRVWB0IUiex<3FrCA4SSZi3WPFlu3d8xk{kKLsBoALB$E$o1%?yadE+{Q85+yRXpt?^NnerJPRM1YQOIjW}Gjas;~>My|Q"
    "uN?vL`279sa{l!EyP$ag<m^6*;sG6We`WH3MvhQ84{D_krSyOX`%_#GX>`4E`#34~(`ol_YP;TBsjvBf2bPn%5u)0l*u&9~t+5um;LL1Q73==m"
    "+ScE#ZtFq*GIf5Nuh8pjXQR|$Z)>r3@3Vh~e}#D(q2-Kk>cDi8;s4@$<=?0L^a)Gs{J+}l=$z=lK*#wIa2S>B#$|EA_GP>P<(24?itX5{t$x$h"
    "v8e?8md@^z7<f*jWvfpcG;~d^5mT(G=Jo(h(TQ?^e!GCtBWTzjgHePFVlgh#bpy<7gCfIxt{O<yJ!GneWms5~4Gem?4@I^wyRz+gI&u``p@8sA"
    "N2LY9k&(%~3lQf$Oy!%3RFGr~R8SEb5DALF@|?#Q_aa>?S~rtQ)o`Q4?SnKtKcTd4CSbf!%5>uQ!godLhJU)H>pO~&n}BVRWWAUGZF)DIudF!="
    ")b`U7BXu)j#}F0yus7;q(F_BzB~XU@p-d=EZd?#xw<jkjH)KWJwosN{8eya+H{YbFxTvUSp<DJg&<(jR=F<c5HiEQrkirZ_A2g&WL4GfdRkZfB"
    "xAr1hE2i|&q*5Enmp-UdI)pgcDft$$y$UslidlaPgh;B@MM7EtdD|CxLaIZ%K=Zz66H+y8it+V8m|=y-!AKQ2q#LTCtER259Iy4jCWBbl3Q*Qm"
    "Z>xZ}Q~?ev?ey0|oAf1K_Cc7Cxgq~@GoSf)_CS~s0*+zXGQ#n^B)D`hv^lK`H}8WeBh)^??S*PhtUY*@EL*!S8r$eC#WSdBbVh#wt1k3<!!bMb"
    "ZvK&nV8%T{u<xYAe)K}vQp0$Dd-PH2eWAXF`=g<}hSdF`x>XuSL2(VSqoKBjRt2Zg{%&Du?FZV&tZ&R8e|{BtpI$Cs{o(!b>iYCv$E&S(IRX`H"
    "h#Z4@wW;)iYBdCVM6Fsx*P~KDz;k=TQth$bcHBx<4ml*_eL%p6K4b``(-v(Uvgm_$Me1h4)&&`XIr;<lqS!aYTBnx%(50j%H(cxDL+tj%c0+At"
    ">h(uF<tP0;>7j%Sp@z|-7jlFShh=(GlQRl)@DV$jW{v-R87H%RTj)g0eCh|t*>)IA1_`#HL7O4;TYj6*I~&|j-;pEZ7j10$MTz6<CvT{aL_u&?"
    "&dQ{6aszuIJXtOXnw=7_yQIvk@FVsf%rIYbW(#H<&M>G@{;Vce{UT66fdUE?P@sSU1r#WtKmi2`C{RFw0tysRpnw7e6eyrT0R;*uP{6+^3Yg(x"
    "Q`1an0~^xhG=b{8V0&1BW^D{B0ONN)#~Ilph1b9E`WIgR!s}mn{U74>e>a%19fPRR{3e4YFsp<3$)eE}&9DvI(OTvGwcZ@1)a@|c6Q>W6_D_*5"
    "SypzZ{nMtJa?iAXD&H%&x$KkIMH$|i_RsYKTSLC?sfy<tx~%%Dr69}I0#y%8Q^lUC`j%|>e>kW)nr6#Q*k;plb=W2^dcd@QuRert&UU5!W1J6{"
    "_K(r;JMEvcZ`wa)N7_GibDFyS)BXVwbC|S$>M^O)ptAMQY5%IO7?9!q)BaWM4#@O9)BZgGXM?5vJCb)pe&Do!55RAKY5%JB24r@Kw13C4t$fC`"
    "e@F4IZBLFdaN57B=kCe6CV!^1e^svy$oElc|Eea2=C9|pe-FU+J=6Ye<7}X`e~qfXKJ8y+Yl)nHBIlpT`6qJziJX5T=by;=CvyJ%m2>{djtqK{"
    "W8NMK{Pv&oZ!^%^&G~0~mXCB*ADbG<`Da<?7+DzfFN6_tEHyAq{m%#<4}%bY-kg8@<sK;K-&VwTxFeLxl1MX=^G}@qi_?E``Y%rZzr37(d@FvS"
    "oPWHvtvUZHRqT+Qe=kZjJ{vygU&Y#S2mkAH{_&|n)6CJs|D$sL?RFse>*xGCK)+qh`PU4Fn}z<o8ViO>dX8_YrY^g>>26N~sB&<(NdjmZZs6;t"
    "=LZ42w1Yfk8iudvwrT4c3UpI3kl~rWNCGIre?|DO2>%t~zasosg#U{0UlIN*!hc2huL%DY;lCpMSA_qH@Lv)B`)`#5@N*y4wvzx>@iT)Z0c=i("
    "2TcOVo4H34z_-zdGm!*Ppnw7e6eyrT0R;*uP(XnK3KUSFfC2>+D4;+A1qvuoK!E}Z6i}dmUw9Hg4uI{K1W?|c1W*-807V#p2m=sd03r<Ffs+7g"
    "psEj*1h75;`a+Tbe%4qrVMz*0QdpAxSds(BHPK*~2a9WBt!<BMvTaM&ZS|nIrtrlN^9P7);;h{_u1QhW#WlTJm)DDqKTSnbMK!I<Akz(PBH6X}"
    "30q=P=9}j2_Xr?*N*|UUlj*uCMv2$|c3pjzVWy5bYR3j)#WO5d@w5OVm>oL&<Jp0M71?n*F-I?HQY(UhNZcVn`pV|PMy;VFIVgT-2>#es#tSbU"
    "!)OKJoQ6MLQStZ@{(nspWfU|6ne_6>Yl%Hn@-X@4S(+rSKsihWFCjVau1KCqj^l0(Y*OT@x)RuAnF#BSgB;Z|F|uXX^L5{}9LH20cwwxXo~0PB"
    "Dgv8?OM`G}5H1bEr9rqf2$u%o(jZ(KgiC{PX%Ik^0HOpCC0rVWOM`G}__qpdIsh;0JFuzBhSUT$(UKtpn;1$wcwiH2rW@F_1B~4j^7L~2-PVvN"
    "c89~blZ0yA+~FYNp#*p+z(WBZ3h+>XhXOnl;GqBy1$ZdHLjfKN@KAt<0z4Gpp#TpBc=-9_p%`wqPdt>qPc)RGe7Vt3LIn^ifKUPYQ319^<``2$"
    "A1pGbI>G2h<`}AD$hvF|9hp<L(~iv9ab>KkMWJ>5{aGG_rXJ_9YHV~Z*Wb(9)G(%sbN9;F_9d{JuNOT8GU+iU(NtyKvD9t0=$(3v;5ef(0B2`E"
    "oSl36+0Vb}xv&z&79qBXKf9H<a(C&5n@aCoJ9_sr&-FKRHn(E#BW~7jSe3+8cU+Wd=#C@X`&^W1KI}!A)pppu7qfbKb|Vt)@b+>4l-=wzJtV_w"
    "<Gv8MiivGGun{)>K-aLRs|ZF+b3NI0Y~<O#=^AEmtouUic16?HWL@oCmC1^>ANA9_Yg@rRJFdwb+xmRhHJS3@*JQF6+jLFl=v`7~9=zy3&#0j}"
    "mG<=}ktWi<@k$@#Cn)yW)uT;A`;I#_wC{~iALGaDs;Q=xedpvst-Q{X0(<2CRC0hkbm#FQYTwiP`t6j2w-HY270C-VT1Z_)Bv86Qcp^8#Qi0}E"
    "b_194F+Pu@r4#^JiQi)^RYFn<$eDly+67d}P@EGd4(y+d*50K$V$GAVH+Ik3;TNk`BJQCsR^>~dGU^IdTd3MX)fTF@P__T<Rc(DL>tBMZ&D}|-"
    "x@~K!Ez4%5T<@zcbrkbMT!TNWM()_QV(J}@oE5Ft$k|lo5%@HR0hd8Lwes_~m%pEVeyyCn+yh-+U(M}@(y{np-qr`MvnxeWXkX_!t~h3&dpwGr"
    "=(eWowyf9_-p->|f{S}7BVi0Lq?z`?%1HM{-Tt!TZK8W`HDx=&V|12Hl>13;*QL(IMs*Exqsy$j*|@9Jyfoh|9QoDLXZrd3`SSef^Lr^Zn_l+*"
    "8qOw)N2oiSN%o=pY@*(uBDArEBa_Q*pu1f|auc7RC;#&w<FWLX!$Tm-!E~Nucu%6QNT5Z;^OejoVJuaFA6#saunq|olHuxxCOf8X*qZ5DwxJrf"
    "fqcW%ELqnz+rf_M7z&og<NqZYYQFkP`so4{|CviqE>JwjJ}LT2Iw#9j@@P^1G5%UQ^L@#MZOsRcScHj0PUQ1~@19qn*C02H!eS|9xX40y2X`rb"
    "+X!94^x>O3*`p?wMOb)F97LtBEORO?&?QT#lVKtPvZch7$W9KO{+hQx(ri9ofBhXv48%GLgu~ZgPwzppiW;B_nS63`Qo$)7V>%Dk#_zy_O)`Ic"
    "MIXC@`39YS+EmObwnOx;Q{8iI->^)>*L2(TJx%pA8=JPP%C2Fno-6yRYHCKS8UdY71KD*oTelQl)v;}14HP^R<_ro9&B54o9mg^p$0zl?3WuXD"
    "?mOkWHCdw|YJJ^8s&1>;bX<fL6%<3obv#Aa0>xD<**9gGRAtw{(-ut=lvC5jmT$Wn#+pH3HrbX{-SaG64?M+i6da&dwZoeu3df-xN-G`Qoh>|k"
    "mS(4xvs%ck5>Sm!6+<-*&`vB>rUT!>l0lk>J_*t~z4=I>C|2(ys4eVk=)>oaBaYR496kEjvQy|!+)|-G@uxd2l5*%1`orGCPAgHJk=CoVM*0Kk"
    "ELyzx*nr&pI7&HU2vvW9w{uJH5*L(Cia7sK7+=zoBh4(`F<_)L%T{y}FF2tcqS=Nnn;LD1SQfOQA7LygI$fnM^QG5sJAkVn20`5)tkSz5o;-Q>"
    "?j0?yj`ZmdPoBf8{tBf;Ll618?%xQh$=3IS^byQ-%TR4itNKWFGy}%p(1-7%+m<XN>&I?=M=+t&f+Pbxr2z&!RAOv_L2D?6<=9hKQ?ceC%|d3N"
    "z%=(v$M!5$Cu`m`WMq1}XTh?!Ez9*0=!RH#<iOQ!UqPm9d#%>kLM6SLpAOlj&?0Pctiw*Zt=}o69w4EAN+++aD7K;9{hhniohsd*s2d!q%rL#~"
    "kE`x-o1UYJ<>{S-g58H&xdl&2X2I^Sb!8Iwc6zTs*9`;@73+1dY=P!%*QHwo-N}oPX+5VI21U=Wv=qanIsLveoc{)mPC`MzPI@kqypSl9(0yFN"
    "qMN|>ZJ(%X8&3_4_lhx9&8fyt4KfrIweEc!vQnAE@ZL;cQ7R*;vXSBIVo?_4aA-6wvJw;cF7Ch}N)5i$BwFzw&syM$?#Zv-zhlwKyzQ1ZH=X4h"
    "Uf!N6#s}ulJ6mlGOa~W5Q7>-3l+vV4dXB4DJQBV=-FsWyh)8x{s7y&f;|lMrFz*lIxcLX^v_~|csTcR)HBAB8Kf<)9k>Hf7k?3MX>O){e99I<>"
    "k-&%qMkFwzKNCi@x690d7*Q|Tj{Adch-1q@u#Hl|HtKz08+8S?+4qQT6}H*m|7R7p*>@JKfo=A8aq7S}`#Mpr!ZrsrSHU)ibZ7(H9MYXDu#K&4"
    "gKZk8p@)KPS}nF=o4tp9KiFpPv3Y3NX662Rex@i}vaFZ_wyFCF21-#B!>s#AaZFRUbmzfg8(ZB6wy||bR>|a=%Cc-*I<~M5tJs&dz;{(w(OgZn"
    "G|Mv`2V)p)1n;JrzNxEViCG{Gu!RC-=(;})Y_qjX_l9j+&KCl<>A*IJi1oX$jq)YIHuY6~^5C$ITEjNnY&{&dQMbT0{`Ye6{b8_8<x-;P>tGvo"
    "IM_yA58E8zth6o2uzI1PV4E)LFeq%pn;H(bq3+XM0)wcej?<OK)W5S-C4@&?UHGi2THWAw==D2LwYqk*duPr*m&J5F=N#<#wv7~|Vh!u6uWLF|"
    "0&E4cg<xtLAOZcrv%J1jac<nXS{`*(QI$stw3Jclg2X7t5h4x&pu$vwV?V87m$Ti!y#G6M-)u+&z*B}+oU_9ILwqaxj0-TkXY(v6Q`)?|Qr5YS"
    "NII*5BmNNWNSXYno8;0yUc9!J)I2!a;+#jPo^EV(&dUp&l7YI}G4+ASwm>n?;yYYOWh#*+3uV={v^&|`6rXYXXb-mR-E2J}>s?C9LMkq>lrLlW"
    "Q-q#GlV0%|*kV}y><s@%P!HlQa~0+lDnf-;Yq?bGgEOt|WZE8>X+HR`m&FBhlWo#)d}hv`#X&*>oZ#PU1lm_ZqLZqaJFv7-l*}bq-;1PLkQML7"
    "pu8LMZr-2AKs<`LTk;hXn^ZpH6vqS{Shn~zKRds*V8_1`eYojm4imMQwRSPf+8dDBw`DBl7hy_}M%KZVMbXyiX$(TcwmmG{%6@F8Nk(;aDUHf`"
    "$VCL7%A0w22IO6vs?L7A$LnHW8#}M&zs)(h+k6M>$^)>TW+CyQ9~0wN3Q%5*xlp0lcCnNS>M`Hqd&l-yHGNOMwLNC}Yhs~plFsTE!r!5Lw7QFJ"
    "O&*x-C!EHLx}$3M=j_)$bI_0s_N%IT4VYB#@Vskj?TA-ZPGrNgzy?9S5}2+Zpu1*|Vvl8OtjX_X2i|n5Sa;)9&&ncMkUe5aB7|#^ORv%leT<|c"
    "A=|NEdfWi2qg#2V^jXT{qZ#fM;rjAbmK3ZVs#WnvnIPTV$z$F5GUG!+FG=-E8lKkqQl;muGCn^V%|T$5i#pfsXeEztl~T6K)XL0&c9vC|t{;AI"
    "%P?Z$Z1ixi8-cU(bw>0;e7(N3)pT0YTLUUb=ot^iZqgKvIyw5=U)tBa*1dAg3)bBQTbGd$*c^j=fupoNp>aHEj?eFV<WAiqR_=Oj8CNSO?LR-h"
    "e);}~KVE&BpB^1b>^O>ZPrr<w+%S&yy6DZx;&`75_K}Y%>Dg5mij}c^wmiRdmLJsbO7wGj;eQ`pxt}hLm+vo+@SZr@S>kx#h+bVGdiQ+T<mhnT"
    ">hD859u5l==4-l%2i_DoT-_)>YXuC~b(-LmHmN(Y#sr+3(c{=+*(qkXE_900FiMKMVaS~;6WXQqmeMH&Nr2l0d{b$MKa))a8d)t~jf!3X?*xFW"
    "qokSWZ&ylJzpo9X?raJy_5IqPU_<_dy-vj(dnJ5aRx6?P3(peUD!M8o;<3U`US<fafTCu<3Ff{d{_g_rvPl&!6BG|>>~4(QmQ6=B4a?MTkA!{u"
    "j@;e`wRS_fb?R}Bow4O%du*tndfCX*#+Gg%3(KC15c)I1$HQR6TLZF{fdjIumwSkS>|L1ea0e)jEkV>kCb31{T#>0oWNP`-W@@Q4seHhrvq{|u"
    "*=31qPc&p}tc5O4Fk96My1%w|n0Ko?Opry_#)q>NdVL95N)5zpi?!oUpo!5Qq2;X3u-1obZY7`T)ad{h_doFFm>=0Z>i7w~096a<FiG`I(}UmA"
    "S$z^G(6!OB)z=MP_mn;?JtkBBwz@{Hz<txDv*Z9hYXL(?P#F-niI-2MG{ey36>gvP&>p9*-DIhU3u3=4(z|1<ObrUw5+6)9UHA1`t#AAkmo|z^"
    "8^xuK;?hQOX`{HbQC!+6E^QQ-Hi}Cd#ifk`c@oHzK%T^<jpEWqacSdU_R_{L=$w#m3!U(dPyGNn+m0s5Ai)+iXfuR<%Zc!LXM_9cJ92>eq75&<"
    "DBryJ>BlpAVqXvp^={mx7n0CO7G=l68hI=Xdk<!quQ@>kGY)4YyxgxNDeGSZ3Mf!OfdUE?P@sSU1r#WtKmi2`C{RFw0tysRpnw7e6eyrT0R;;9"
    "7exUxJZzqn32k6Q&Xy+H+hGOUo!ps6<60;8)wE_p2@pzvPy+s>O2EdvYAiZS`!MP=aDL5UL>=DDQhaNMZP+A3Q(fL)>kX`5w==rE{eLOMTSE"
)


def historical_transport() -> dict:
    payload = "".join(HISTORICAL_TRANSPORT_B85).encode("ascii")
    return json.loads(zlib.decompress(base64.b85decode(payload)).decode("utf-8"))


def historical_api() -> dict:
    payload = "".join(HISTORICAL_API_B85).encode("ascii")
    return json.loads(zlib.decompress(base64.b85decode(payload)).decode("utf-8"))


def check_rows(run: int = 1, job: int = 2) -> list[dict]:
    return [{
        "name": release.CI_CONTEXT,
        "state": "SUCCESS",
        "bucket": "pass",
        "link": f"https://github.com/owner/repo/actions/runs/{run}/job/{job}",
        "workflow": "CI",
    }]


def ci_evidence_responses(repository: str, head: str, *, run: int, job: int,
                          candidate: bool = False,
                          candidate_step: bool | None = None) -> dict[str, dict]:
    """Build the exact Actions and check-run records consumed by _ci_evidence."""
    if candidate_step is None:
        candidate_step = candidate
    common = {"head_sha": head, "status": "completed", "conclusion": "success"}
    steps = [{
        "name": "Verify revision and check committed diff",
        "conclusion": "success",
    }]
    steps.extend({"name": name, "conclusion": "success"} for name in release.RELEASE_CI_STEPS)
    if candidate_step:
        steps.append({
            "name": "Validate exact release candidate",
            "conclusion": "success",
        })
    return {
        f"/repos/{repository}/actions/runs/{run}": {
            "id": run, "run_attempt": 1, "event": "pull_request",
            "path": ".github/workflows/ci.yml", **common,
        },
        f"/repos/{repository}/actions/jobs/{job}": {
            "id": job, "run_id": run, "run_attempt": 1,
            "name": release.CI_CONTEXT, "steps": steps, **common,
        },
        f"/repos/{repository}/check-runs/{job}": {
            "id": job, "name": release.CI_CONTEXT,
            "app": {"slug": "github-actions"}, **common,
        },
    }


def serialize_record(version: str, record: dict[str, str]) -> str:
    start, end = release.RECORD_MARKERS[version]
    return "\n\n".join(
        [start, *(f"{key}={value}" for key, value in record.items()), end]
    )


def record_body(version: str = "v2", *, bridge: str = "2" * 40,
                base: str = "1" * 40, operation_run_id: int = 1,
                check_run_id: int = 155371683042, source_run: int = 1,
                source_job: int = 2) -> str:
    prepared = release.PreparedRevision(
        "a" * 40, "b" * 40, "c" * 40, "d" * 40,
        bridge, "e" * 40, base, "f" * 40, None,
        release.LEGACY_INVENTORY, release.LEGACY_INVENTORY,
    )
    run = {
        "id": operation_run_id,
        "run_attempt": 1,
        "actor": {"id": release.OWNER_ID},
        "triggering_actor": {"id": release.OWNER_ID},
        "event": "workflow_dispatch",
        "head_branch": "main",
        "path": ".github/workflows/native-skill-release-controller.yml",
        "head_sha": "a" * 40,
    }
    with patch.dict(os.environ, {"OPERATION": "publish", "RELEASE_APP_ID": "19"}):
        body = release.release_record_body(
            prepared, release.Version.parse("1.2.0"), 83, check_run_id,
            "v1.1.2", release.COMPATIBILITY_DISPOSITION, 82,
            [check_rows(source_run, source_job)[0]["link"]],
            check_rows(source_run, source_job),
            check_rows(source_run, source_job),
            [release.CI_CONTEXT], run, "issuecomment-1:abc",
        )
    if version == "v2":
        return body
    with patch.dict(os.environ, {"RELEASE_APP_ID": "19"}):
        record = release.parse_release_record(body)
        for field in V2_ONLY_FIELDS:
            record.pop(field)
        return serialize_record("v1", record)


def rewrite_commit(git_repo, base: str, *, remove: set[str] | None = None,
                   files: dict[str, bytes | str] | None = None,
                   message: str) -> str:
    """Create a commit while allowing the inventory transition to remove files."""
    remove = remove or set()
    files = files or {}
    with tempfile.TemporaryDirectory(prefix="autonomous-orchestration-index-") as directory:
        env = {"GIT_INDEX_FILE": str(Path(directory) / "index")}
        git_repo.run("read-tree", base, env=env)
        if remove:
            git_repo.run(
                "update-index", "--force-remove", "--", *sorted(remove), env=env,
            )
        for path, content in sorted(files.items()):
            if isinstance(content, str):
                content = content.encode("utf-8")
            blob = git_repo.runner.run(
                ["git", "hash-object", "-w", "--stdin"],
                cwd=git_repo.root, input_data=content.decode("utf-8"),
            ).stdout.strip()
            git_repo.run(
                "update-index", "--add", "--cacheinfo",
                f"100644,{blob},{path}", env=env,
            )
        tree = git_repo.run("write-tree", env=env)
    return git_repo.commit_tree(tree, [base], message)


class CommentsAPI:
    """Serve only the issue-comment collection used by acceptance discovery."""

    def __init__(self, repository: str, comments: list[dict]):
        self.repository = repository
        self.comments = comments

    def api(self, path, **kwargs):
        expected = f"/repos/{self.repository}/issues/1/comments?per_page=100&page=1"
        if path != expected:
            raise AssertionError(path)
        return list(self.comments)


class APIGitHub:
    """Serve exactly the API records a focused production test consumes."""

    def __init__(self, responses: dict[str, dict], repository: str = "owner/repo"):
        self.repository = repository
        self.responses = responses

    def api(self, path, **kwargs):
        if path not in self.responses:
            raise AssertionError((path, kwargs))
        return self.responses[path]


class HistoricalAttestationRunner:
    """Return native verification evidence for the unchanged v1.1.2 release."""

    def run(self, command, *, cwd=None, env=None, input_data=None,
            check=True, timeout=None):
        if command[:3] != ["gh", "release", "verify"] or command[3] != "v1.1.2":
            raise AssertionError(command)
        return subprocess.CompletedProcess(
            command, 0,
            _native_attestation_evidence(
                V112_TARGET, repository=REPOSITORY, release_id=488328006,
                tag="v1.1.2",
            ),
            "",
        )


class HistoricalGitHub(release.GitHub):
    """Replay immutable historical PR, CI, release and attestation evidence."""

    def __init__(self, payload: dict, git_repo, api_payload: dict | None = None):
        super().__init__(REPOSITORY, runner=HistoricalAttestationRunner())
        self.git = git_repo
        self.prs = {}
        for item in payload["pull_requests"]:
            pr = dict(item)
            if pr.get("labels") and isinstance(pr["labels"][0], str):
                pr["labels"] = [{"name": name} for name in pr["labels"]]
            self.prs[pr["number"]] = pr
        self.comments = {item["id"]: item for item in payload["comments"]}
        self.releases = {item["id"]: item for item in payload["releases"]}
        self.api_payload = api_payload or {}
        for key in ("release_v111", "release_v112"):
            item = self.api_payload.get(key)
            if item:
                self.releases[item["id"]] = item
        self.runs = {
            value["id"]: value for key, value in self.api_payload.items()
            if key.endswith("_run")
        }
        self.jobs = {
            value["id"]: value for key, value in self.api_payload.items()
            if key.endswith("_job")
        }
        self.checks = {
            value["id"]: value for key, value in self.api_payload.items()
            if key.endswith("_check")
        }

    def api(self, path, **kwargs):
        key = path.removeprefix(f"/repos/{self.repository}/")
        if key == "branches/main":
            return {"commit": {"sha": ISSUE_84_MERGE}}
        if key.startswith("commits/") and key.endswith("/pulls"):
            sha = key.split("/")[1]
            return [pr for pr in self.prs.values() if pr["merge_commit_sha"] == sha]
        if key.startswith("commits/") and "/check-runs?" in key:
            sha = key.split("/")[1]
            rows = [item for item in self.checks.values()
                    if item.get("head_sha") == sha]
            return {"total_count": len(rows), "check_runs": rows}
        if key.startswith("pulls/"):
            return self.prs[int(key.split("/")[1])]
        if key.startswith("issues/comments/"):
            return self.comments[int(key.split("/")[2])]
        if key.startswith("releases/tags/"):
            tag = key.split("/")[2]
            matches = [item for item in self.releases.values()
                       if item.get("tag_name") == tag]
            if len(matches) != 1:
                raise AssertionError((path, tag))
            return matches[0]
        if key.startswith("releases/"):
            return self.releases[int(key.split("/")[1])]
        if key.startswith("actions/runs/"):
            return self.runs[int(key.split("/")[2])]
        if key.startswith("actions/jobs/"):
            return self.jobs[int(key.split("/")[2])]
        if key.startswith("check-runs/"):
            return self.checks[int(key.split("/")[1])]
        raise AssertionError((path, kwargs))

    def resolve_tag(self, tag: str) -> str:
        return self.git.resolve(f"refs/tags/{tag}")

    def release(self, release_id: int) -> dict:
        return self.releases[release_id]


class CompatibilityReferenceTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        env = patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        self.root = Path(directory.name)
        self.hub = ControlledGitHub(self.root)
        self.controller = release.ReleaseController(self.root, self.hub.repository)
        self.controller.github = self.hub
        self.git = self.hub.git
        self.legacy = self.make_legacy(self.hub.source)
        self.production_historical = {
            key: dict(value)
            for key, value in release.HISTORICAL_COMPATIBILITY_EVIDENCE.items()
        }
        historical = patch.dict(release.HISTORICAL_COMPATIBILITY_EVIDENCE, {
            "historical:BASELINE": {
                "revision": self.legacy,
                "inventory": release.LEGACY_INVENTORY,
                "hosts": SUPPORTED_HOSTS,
            },
        })
        historical.start()
        self.addCleanup(historical.stop)
        self.baseline = self.restore_current(self.legacy, self.hub.source)
        self.main = self.git.commit_tree(
            self.git.tree(self.baseline), [self.legacy, self.baseline],
            "Owner-approved baseline integration",
        )
        self.git.run("update-ref", "refs/heads/main", self.main)
        self.hub.prs[2] = {
            "number": 2,
            "title": "Qualified baseline",
            "base": {"ref": "main", "sha": self.legacy},
            "head": {"sha": self.baseline},
            "merge_commit_sha": self.main,
            "state": "closed",
            "merged_at": "2026-01-01T00:00:00Z",
            "merged_by": self.hub.owner,
            "user": {"login": "maintainer"},
            "body": "Prior substantive integration",
        }
        self.add_observation(
            9001, self.baseline, self.legacy, "historical:BASELINE",
            pass_hosts=SUPPORTED_HOSTS,
        )
        self.proposed = self.child(self.baseline, "unrelated compatibility evidence")

    def make_legacy(self, base: str) -> str:
        process = self.git.show(base, "docs/PROCESS.md").decode("utf-8")
        process, count = re.subn(
            r"(?m)^Skill inventory contract: \S+\s*$",
            "Skill inventory contract: three-v1",
            process,
        )
        self.assertEqual(count, 1)
        remove = release.package_paths(release.CURRENT_INVENTORY) - release.package_paths(
            release.LEGACY_INVENTORY
        )
        return rewrite_commit(
            self.git, base, remove=remove,
            files={"docs/PROCESS.md": process}, message="Historical three-Skill source",
        )

    def restore_current(self, base: str, source: str) -> str:
        files = {
            path: self.git.show(source, path)
            for path in release.package_paths(release.CURRENT_INVENTORY)
        }
        files["docs/PROCESS.md"] = self.git.show(source, "docs/PROCESS.md")
        return rewrite_commit(
            self.git, base, files=files, message="Qualified five-Skill reference",
        )

    def child(self, base: str, content: str) -> str:
        tree = self.git.write_tree(base, {"unrelated.txt": content.encode()})
        return self.git.commit_tree(tree, [base], "Unrelated source change")

    def add_observation(self, comment_id: int, reference: str, baseline: str,
                        baseline_evidence: str, *, pass_hosts: set[str],
                        inherited_hosts: set[str] | None = None,
                        inventory: str = release.CURRENT_INVENTORY) -> dict:
        inherited_hosts = inherited_hosts or set()
        scope = " and ".join(sorted(pass_hosts))
        lines = [
            f"Compatibility PASS {self.git.tree(reference)} {scope}",
            f"Inventory: {inventory}",
            f"Reference: {reference}",
            f"Baseline: {baseline}",
            f"Baseline evidence: {baseline_evidence}",
            "Skills: " + ", ".join(release.inventory_skills(inventory)),
        ]
        if inventory == release.CURRENT_INVENTORY:
            lines.append(
                "Threat model: " + self.git.blob_sha(reference, "docs/THREAT_MODEL.md")
            )
        for host in ("ChatGPT Workspace", "Codex"):
            if host in pass_hosts:
                lines.append(f"{host}: PASS")
            elif host in inherited_hosts:
                lines.append(f"{host}: INHERITED {baseline}")
        comment = {
            "id": comment_id,
            "user": {"id": release.OWNER_ID},
            "issue_url": f"https://api.github.com/repos/{self.hub.repository}/issues/59",
            "created_at": "2026-01-01T00:00:00Z",
            "updated_at": "2026-01-01T00:00:00Z",
            "body": "\n".join(lines),
        }
        self.hub.native[f"issues/comments/{comment_id}"] = comment
        return comment

    def source(self, reference: str, reference_evidence: str,
               baseline: str, baseline_evidence: str, *,
               compatibility: str = "reuse",
               affected_hosts: list[str] | None = None,
               head: str | None = None,
               substantive_head: str | None = None,
               substantive_base: str | None = None) -> dict:
        target = head or self.proposed
        substantive = substantive_head or target
        return {
            "acceptance_protocol": 2,
            "acceptance": "issuecomment-9999:" + "0" * 64,
            "acceptance_created_at": "2026-01-03T00:00:00Z",
            "compatibility": compatibility,
            "compatibility_reference": reference,
            "compatibility_reference_evidence": reference_evidence,
            "compatibility_baseline": baseline,
            "compatibility_baseline_evidence": baseline_evidence,
            "affected_hosts": affected_hosts or [],
            "inventory": release.CURRENT_INVENTORY,
            "head": {"sha": target},
            "base": {"sha": substantive_base or self.main},
            "substantive_head": substantive,
            "substantive_base": substantive_base or self.main,
            "substantive_tree": self.git.tree(substantive),
        }

    def integrate(self, number: int, head: str, base: str | None = None, *,
                  user: str = "maintainer", merged_by: dict | None = None,
                  advance: bool = True) -> str:
        base = base or self.main
        merge = self.git.commit_tree(
            self.git.tree(head), [base, head],
            f"Owner-approved prior integration {number}",
        )
        self.hub.prs[number] = {
            "number": number,
            "title": f"Prior PR {number}",
            "base": {"ref": "main", "sha": base},
            "head": {"sha": head},
            "merge_commit_sha": merge,
            "state": "closed",
            "merged_at": "2026-01-02T00:00:00Z",
            "merged_by": merged_by if merged_by is not None else self.hub.owner,
            "user": {"login": user},
            "body": f"Prior integration {number}",
        }
        if advance:
            self.main = merge
            self.git.run("update-ref", "refs/heads/main", merge)
        return merge

    def test_unchanged_contract_reuses_previously_qualified_reference(self):
        source = self.source(
            self.baseline, "issuecomment-9001",
            self.baseline, "issuecomment-9001",
        )
        self.assertEqual(
            self.controller._compatibility(source, self.proposed),
            release.COMPATIBILITY_DISPOSITION,
        )

    def test_native_release_transition_compatibility_cases_match_production(self):
        fixture = json.loads(
            (ROOT / "tests/fixtures/native_release_transition.json").read_text()
        )
        self.assertEqual(fixture["owner_id"], release.OWNER_ID)
        third = self.child(self.proposed, "third fixture revision")
        actual = {
            "R1": self.baseline,
            "R2": self.proposed,
            "R3": third,
            "BASELINE": self.legacy,
        }
        replacements = {}
        revision = fixture["compatibility"]["revisions"]
        for alias, sha in actual.items():
            replacements[revision[alias]["sha"]] = sha
            if "tree" in revision[alias]:
                replacements[revision[alias]["tree"]] = self.git.tree(sha)
        threat_model_blob = revision["R1"]["threat_model_blob"]
        replacements[threat_model_blob] = self.git.blob_sha(
            self.baseline, "docs/THREAT_MODEL.md"
        )

        def bind(value: str) -> str:
            for old, new in replacements.items():
                value = value.replace(old, new)
            return value

        observations = fixture["compatibility"]["observations"]
        for alias, observation in observations.items():
            comment_id = observation["comment_id"]
            self.hub.native[f"issues/comments/{comment_id}"] = {
                "id": comment_id,
                "user": {"id": release.OWNER_ID},
                "issue_url": (
                    f"https://api.github.com/repos/{self.hub.repository}/issues/59"
                ),
                "created_at": observation["created_at"],
                "updated_at": observation["updated_at"],
                "body": bind(observation["body"]),
            }

        for case in fixture["compatibility"]["cases"]:
            with self.subTest(case=case["id"]):
                observation = observations[case["observation"]]
                self.assertIn(
                    f"issuecomment-{observation['comment_id']}",
                    (
                        case["compatibility_reference_evidence"],
                        case["compatibility_baseline_evidence"],
                    ),
                )
                candidate = bind(case["candidate"])
                source = self.source(
                    bind(case["compatibility_reference"]),
                    case["compatibility_reference_evidence"],
                    bind(case["compatibility_baseline"]),
                    case["compatibility_baseline_evidence"],
                    compatibility=case["compatibility"],
                    affected_hosts=case["affected_hosts"],
                    head=candidate,
                    substantive_head=candidate,
                )
                source["acceptance_created_at"] = case["acceptance_created_at"]
                expected = case["expected"]
                if expected["valid"]:
                    result = self.controller._compatibility(source, candidate)
                    if case["compatibility"] == "reuse":
                        self.assertEqual(result, release.COMPATIBILITY_DISPOSITION)
                    else:
                        self.assertEqual(result, case["compatibility"])
                else:
                    with self.assertRaisesRegex(
                        release.ReleaseError, re.escape(expected["error"]),
                    ):
                        self.controller._compatibility(source, candidate)

    def test_reuse_rejects_current_integration_as_its_own_reference(self):
        self.add_observation(
            9101, self.proposed, self.baseline, "issuecomment-9001",
            pass_hosts=SUPPORTED_HOSTS,
        )
        source = self.source(
            self.proposed, "issuecomment-9101",
            self.proposed, "issuecomment-9101",
        )
        with self.assertRaisesRegex(release.ReleaseError, "current integration"):
            self.controller._compatibility(source, self.proposed)

    def test_reference_observation_must_be_authenticated_unedited_and_prior(self):
        valid = self.add_observation(
            9102, self.proposed, self.baseline, "issuecomment-9001",
            pass_hosts={"Codex"}, inherited_hosts={"ChatGPT Workspace"},
        )
        source = self.source(
            self.proposed, "issuecomment-9102",
            self.baseline, "issuecomment-9001",
            compatibility="focused-pass:issuecomment-9102",
            affected_hosts=["Codex"],
        )
        self.assertEqual(
            self.controller._compatibility(source, self.proposed),
            "focused-pass:issuecomment-9102",
        )
        changes = (
            ({"user": {"id": 1}}, "not authenticated or was edited"),
            ({"updated_at": "2026-01-02T00:00:00Z"}, "not authenticated or was edited"),
            ({"issue_url": f"https://api.github.com/repos/{self.hub.repository}/issues/1"},
             "not authenticated or was edited"),
            ({"created_at": "2026-01-04T00:00:00Z",
              "updated_at": "2026-01-04T00:00:00Z"}, "postdates acceptance"),
        )
        for change, message in changes:
            with self.subTest(change=change), patch.dict(valid, change):
                with self.assertRaisesRegex(release.ReleaseError, message):
                    self.controller._compatibility(source, self.proposed)
        with patch.dict(valid, {
                "created_at": "2026-01-03T00:00:00Z",
                "updated_at": "2026-01-03T00:00:00Z"}):
            equal_source = dict(source, acceptance="issuecomment-1:" + "0" * 64)
            with self.assertRaisesRegex(
                    release.ReleaseError, "does not precede acceptance"):
                self.controller._compatibility(equal_source, self.proposed)

        original = valid["body"]
        host_mutations = (
            ("\n".join(line for line in original.splitlines()
                        if not line.startswith("Codex:")), "lacks a host disposition"),
            ("\n".join(line for line in original.splitlines()
                        if not line.startswith("ChatGPT Workspace:")), "lacks a host disposition"),
            (original.rsplit("\n", 1)[0], "lacks a host disposition"),
            (original.replace("Codex: PASS", "Codex: PASSED"), "lacks a host disposition"),
            (original.replace("Codex: PASS", "Codex: PASS extra"), "lacks a host disposition"),
        )
        for body, message in host_mutations:
            with self.subTest(mutation=body[-80:]):
                valid["body"] = body
                with self.assertRaisesRegex(release.ReleaseError, message):
                    self.controller._compatibility(source, self.proposed)
        valid["body"] = original

    def test_focused_requalification_requires_matching_acceptance_baseline(self):
        self.add_observation(
            9002, self.baseline, self.legacy, "historical:BASELINE",
            pass_hosts=SUPPORTED_HOSTS,
        )
        valid = self.add_observation(
            9110, self.proposed, self.baseline, "issuecomment-9002",
            pass_hosts={"Codex"}, inherited_hosts={"ChatGPT Workspace"},
        )
        source = self.source(
            self.proposed, "issuecomment-9110",
            self.baseline, "issuecomment-9001",
            compatibility="focused-pass:issuecomment-9110",
            affected_hosts=["Codex"],
        )
        self.assertIn("Baseline evidence: issuecomment-9002", valid["body"])
        self.assertNotEqual(
            "issuecomment-9002", source["compatibility_baseline_evidence"],
        )
        with self.assertRaisesRegex(
                release.ReleaseError, "baseline does not match acceptance"):
            self.controller._compatibility(source, self.proposed)

    def test_historical_compatibility_mapping_rejects_unknown_revision_and_inventory(self):
        production = self.production_historical["historical:BASELINE"]
        self.assertEqual(production["revision"], release.BASELINE)
        self.assertEqual(production["inventory"], release.LEGACY_INVENTORY)
        self.assertEqual(production["hosts"], SUPPORTED_HOSTS)
        with self.assertRaisesRegex(release.ReleaseError, "Unknown historical"):
            self.controller._qualified_reference(
                self.legacy, "historical:UNKNOWN", release.LEGACY_INVENTORY,
                None, None, allow_historical=True,
            )
        with patch.dict(release.HISTORICAL_COMPATIBILITY_EVIDENCE, {
                "historical:BASELINE": {
                    **release.HISTORICAL_COMPATIBILITY_EVIDENCE["historical:BASELINE"],
                    "revision": "0" * 40,
                },
        }):
            with self.assertRaisesRegex(release.ReleaseError, "does not bind the reference"):
                self.controller._qualified_reference(
                    self.legacy, "historical:BASELINE", release.LEGACY_INVENTORY,
                    None, None, allow_historical=True,
                )
        with self.assertRaisesRegex(release.ReleaseError, "wrong inventory"):
            self.controller._qualified_reference(
                self.legacy, "historical:BASELINE", release.CURRENT_INVENTORY,
                None, None, allow_historical=True,
            )
        with patch.dict(release.HISTORICAL_COMPATIBILITY_EVIDENCE, {
                "historical:BASELINE": {
                    "revision": self.legacy,
                    "inventory": release.CURRENT_INVENTORY,
                    "hosts": SUPPORTED_HOSTS,
                },
        }):
            with self.assertRaisesRegex(release.ReleaseError, "wrong inventory"):
                self.controller._qualified_reference(
                    self.legacy, "historical:BASELINE", release.LEGACY_INVENTORY,
                    None, None, allow_historical=True,
                )
        qualified = self.controller._qualified_reference(
            self.legacy, "historical:BASELINE", release.LEGACY_INVENTORY,
            None, None, allow_historical=True,
        )
        self.assertEqual(qualified["coverage"], SUPPORTED_HOSTS)
        self.assertEqual(qualified["baseline"], self.legacy)

    def test_reference_rejects_unqualified_substituted_and_incomplete_observations(self):
        source = self.source(
            self.proposed, "issuecomment-9103",
            self.baseline, "issuecomment-9001",
            compatibility="focused-pass:issuecomment-9103",
            affected_hosts=["Codex"],
        )
        unqualified = self.add_observation(
            9103, self.proposed, self.baseline, "issuecomment-9001",
            pass_hosts=SUPPORTED_HOSTS,
        )
        original = unqualified["body"]
        unqualified["body"] = "\n".join((
            "Compatibility PASS " + self.git.tree(self.proposed) + " Codex",
            "Inventory: " + release.CURRENT_INVENTORY,
            "Reference: " + self.proposed,
            "Skills: " + ", ".join(release.inventory_skills(release.CURRENT_INVENTORY)),
        ))
        with self.assertRaisesRegex(release.ReleaseError, "baseline"):
            self.controller._compatibility(source, self.proposed)

        self.add_observation(
            9104, self.baseline, self.legacy, "historical:BASELINE",
            pass_hosts=SUPPORTED_HOSTS,
        )
        source["compatibility_reference_evidence"] = "issuecomment-9104"
        source["compatibility"] = "focused-pass:issuecomment-9104"
        with self.assertRaisesRegex(release.ReleaseError, "bind the reference"):
            self.controller._compatibility(source, self.proposed)

        incomplete = self.add_observation(
            9105, self.proposed, self.baseline, "issuecomment-9001",
            pass_hosts={"Codex"}, inherited_hosts={"ChatGPT Workspace"},
        )
        complete = incomplete["body"]
        threat_line = "Threat model: " + self.git.blob_sha(
            self.proposed, "docs/THREAT_MODEL.md",
        )
        for line in ("Codex: PASS", threat_line):
            incomplete["body"] = "\n".join(
                item for item in complete.splitlines() if item != line
            )
            source["compatibility_reference_evidence"] = "issuecomment-9105"
            source["compatibility"] = "focused-pass:issuecomment-9105"
            with self.subTest(missing=line), self.assertRaises(release.ReleaseError):
                self.controller._compatibility(source, self.proposed)

    def test_reported_codex_failure_blocks_reuse_despite_identical_metadata(self):
        source = self.source(
            self.baseline, "issuecomment-9001",
            self.baseline, "issuecomment-9001",
            affected_hosts=["Codex"],
        )
        with self.assertRaisesRegex(release.ReleaseError, "Host integration"):
            self.controller._compatibility(source, self.proposed)

    def test_observation_rejects_contradictory_duplicate_and_unknown_lines(self):
        observation = self.add_observation(
            9200, self.baseline, self.legacy, "historical:BASELINE",
            pass_hosts=SUPPORTED_HOSTS,
        )
        valid = observation["body"]
        source = self.source(
            self.baseline, "issuecomment-9200",
            self.baseline, "issuecomment-9200",
        )
        mutations = (
            (valid.replace("Codex: PASS", "Codex: FAIL\nCodex: PASS"),
             "contradictory host"),
            (valid.replace("Codex: PASS", "Codex: PASS unresolved failure"),
             "host disposition"),
            (valid.replace("Codex: PASS", "Codex: INHERITED not-a-commit"),
             "invalid inherited disposition"),
            (valid + "\nReference: " + self.baseline, "duplicate fields"),
            (valid + "\nUnrecognized: note", "unknown field"),
        )
        for body, message in mutations:
            with self.subTest(message=message):
                observation["body"] = body
                with self.assertRaisesRegex(release.ReleaseError, message):
                    self.controller._compatibility(source, self.proposed)
        observation["body"] = valid

    def test_codex_only_requalification_inherits_unaffected_chatgpt_evidence(self):
        comment = self.add_observation(
            9106, self.proposed, self.baseline, "issuecomment-9001",
            pass_hosts={"Codex"}, inherited_hosts={"ChatGPT Workspace"},
        )
        source = self.source(
            self.proposed, "issuecomment-9106",
            self.baseline, "issuecomment-9001",
            compatibility="focused-pass:issuecomment-9106",
            affected_hosts=["Codex"],
        )
        self.assertEqual(
            self.controller._compatibility(source, self.proposed),
            "focused-pass:issuecomment-9106",
        )
        qualified = self.controller._qualified_reference(
            self.proposed, "issuecomment-9106", release.CURRENT_INVENTORY,
            source["acceptance"], source["acceptance_created_at"],
            allow_historical=False,
        )
        self.assertEqual(qualified["pass_hosts"], {"Codex"})
        self.assertEqual(qualified["coverage"], SUPPORTED_HOSTS)
        self.assertIn("ChatGPT Workspace: INHERITED " + self.baseline, comment["body"])

    def test_compatibility_hold_blocks_even_when_contract_reuse_is_valid(self):
        source = self.source(
            self.baseline, "issuecomment-9001",
            self.baseline, "issuecomment-9001",
        )
        self.assertEqual(
            self.controller._compatibility(source, self.proposed),
            release.COMPATIBILITY_DISPOSITION,
        )
        with patch.dict(os.environ, {"RELEASE_COMPATIBILITY_HOLD": "Codex failure"}):
            with self.assertRaisesRegex(release.ReleaseError, "compatibility"):
                self.controller._check_hold()
            with self.assertRaisesRegex(release.ReleaseError, "compatibility"):
                self.controller.promote({}, self.proposed, [])
        with patch.dict(os.environ, {"RELEASE_COMPATIBILITY_HOLD": ""}):
            self.controller._check_hold()


    def test_ordinary_protocol_one_uses_controller_selected_baseline(self):
        changed = rewrite_commit(
            self.git, self.legacy,
            files={
                f"{release.PACKAGE}/skills/delegation-executor/agents/openai.yaml":
                    b"changed discovery metadata\n",
            },
            message="Changed discovery metadata",
        )
        source = {
            "acceptance_protocol": 1,
            "compatibility": "reuse",
            "compatibility_reference": changed,
            "compatibility_reference_evidence": "issuecomment-9999",
            "compatibility_baseline": changed,
            "compatibility_baseline_evidence": "issuecomment-9999",
            "affected_hosts": [],
            "inventory": release.LEGACY_INVENTORY,
        }
        controller = release.ReleaseController(
            self.root, "danielbyon/development-process",
        )
        controller.github = self.hub
        with patch.object(release, "BASELINE", self.legacy):
            with self.assertRaisesRegex(release.ReleaseError, "Host integration"):
                controller._compatibility(source, changed)

    def test_reuse_requires_prior_substantive_owner_integrated_reference(self):
        first_parent = self.git.run(
            "rev-list", "--first-parent", self.main,
        ).splitlines()
        self.assertNotIn(self.baseline, first_parent)
        source = self.source(
            self.baseline, "issuecomment-9001",
            self.baseline, "issuecomment-9001",
        )
        self.assertEqual(
            self.controller._compatibility(source, self.proposed),
            release.COMPATIBILITY_DISPOSITION,
        )

        branch_only = self.child(self.baseline, "commit only in current PR branch")
        candidate = self.child(branch_only, "current candidate")
        self.add_observation(
            9301, branch_only, self.baseline, "issuecomment-9001",
            pass_hosts=SUPPORTED_HOSTS,
        )
        branch_source = self.source(
            branch_only, "issuecomment-9301",
            branch_only, "issuecomment-9301",
            head=candidate,
        )
        with self.assertRaisesRegex(
                release.ReleaseError, "not a prior integrated PR head"):
            self.controller._compatibility(branch_source, candidate)

        mechanical_head = self.child(self.main, "mechanical head")
        self.integrate(3, mechanical_head, user="fixture[bot]")
        after_mechanical = self.child(mechanical_head, "candidate after mechanical")
        self.add_observation(
            9302, mechanical_head, self.baseline, "issuecomment-9001",
            pass_hosts=SUPPORTED_HOSTS,
        )
        mechanical_source = self.source(
            mechanical_head, "issuecomment-9302",
            mechanical_head, "issuecomment-9302",
            head=after_mechanical,
        )
        with self.assertRaisesRegex(
                release.ReleaseError, "not a prior substantive integration"):
            self.controller._compatibility(mechanical_source, after_mechanical)

        ownerless_head = self.child(self.main, "ownerless head")
        self.integrate(4, ownerless_head, merged_by={"id": 1})
        after_ownerless = self.child(ownerless_head, "candidate after ownerless")
        self.add_observation(
            9303, ownerless_head, self.baseline, "issuecomment-9001",
            pass_hosts=SUPPORTED_HOSTS,
        )
        ownerless_source = self.source(
            ownerless_head, "issuecomment-9303",
            ownerless_head, "issuecomment-9303",
            head=after_ownerless,
        )
        with self.assertRaisesRegex(
                release.ReleaseError, "lacks authenticated Owner integration"):
            self.controller._compatibility(ownerless_source, after_ownerless)

        side_head = self.child(self.main, "side branch head")
        self.integrate(5, side_head, base=self.main, advance=False)
        side_candidate = self.child(side_head, "candidate on side branch")
        self.add_observation(
            9304, side_head, self.baseline, "issuecomment-9001",
            pass_hosts=SUPPORTED_HOSTS,
        )
        side_source = self.source(
            side_head, "issuecomment-9304",
            side_head, "issuecomment-9304",
            head=side_candidate,
        )
        with self.assertRaisesRegex(
                release.ReleaseError, "not a prior integrated PR head"):
            self.controller._compatibility(side_source, side_candidate)

    def test_direct_pass_cannot_use_same_revision_as_baseline(self):
        self.add_observation(9011, self.proposed, self.legacy, "historical:BASELINE",
                             pass_hosts=SUPPORTED_HOSTS)
        self.add_observation(9012, self.proposed, self.proposed, "issuecomment-9011",
                             pass_hosts=SUPPORTED_HOSTS)
        source = self.source(
            self.proposed, "issuecomment-9012", self.proposed, "issuecomment-9011",
            compatibility="focused-pass:issuecomment-9012", affected_hosts=sorted(SUPPORTED_HOSTS),
        )
        with self.assertRaisesRegex(release.ReleaseError, "prior integrated"):
            self.controller._compatibility(source, self.proposed)

    def test_inheritance_rejects_self_and_unmerged_intermediate_head(self):
        for baseline in (self.proposed, self.baseline):
            self.add_observation(9011, baseline, self.legacy, "historical:BASELINE",
                                 pass_hosts=SUPPORTED_HOSTS)
            self.add_observation(9012, self.proposed, baseline, "issuecomment-9011",
                                 pass_hosts={"Codex"}, inherited_hosts={"ChatGPT Workspace"})
            source = self.source(
                self.proposed, "issuecomment-9012", baseline, "issuecomment-9011",
                compatibility="focused-pass:issuecomment-9012", affected_hosts=["Codex"],
                substantive_base=self.legacy,
            )
            with self.subTest(reference=baseline), self.assertRaisesRegex(
                    release.ReleaseError, "prior integrated"):
                self.controller._compatibility(source, self.proposed)

    def test_inheritance_rechecks_each_prior_integrations_own_base(self):
        intermediate = self.child(self.main, "unmerged")
        first = self.child(intermediate, "first reviewed head")
        self.add_observation(9013, intermediate, self.baseline, "issuecomment-9001",
                             pass_hosts=SUPPORTED_HOSTS)
        self.add_observation(9014, first, intermediate, "issuecomment-9013",
                             pass_hosts={"Codex"}, inherited_hosts={"ChatGPT Workspace"})
        self.integrate(3, first)
        head = self.child(self.main, "next")
        source = self.source(first, "issuecomment-9014", first, "issuecomment-9014", head=head)
        with self.assertRaisesRegex(release.ReleaseError, "prior integrated"):
            self.controller._compatibility(source, head)

    def test_inherited_host_evidence_requires_ancestor_baseline(self):
        sibling = self.child(self.main, "sibling baseline")
        self.add_observation(
            9310, sibling, self.baseline, "issuecomment-9001",
            pass_hosts=SUPPORTED_HOSTS,
        )
        self.add_observation(
            9311, self.proposed, sibling, "issuecomment-9310",
            pass_hosts={"Codex"}, inherited_hosts={"ChatGPT Workspace"},
        )
        sibling_source = self.source(
            self.proposed, "issuecomment-9311",
            sibling, "issuecomment-9310",
            compatibility="focused-pass:issuecomment-9311",
            affected_hosts=["Codex"],
        )
        with self.assertRaisesRegex(release.ReleaseError, "not an ancestor"):
            self.controller._compatibility(sibling_source, self.proposed)

        self.add_observation(
            9312, self.proposed, self.baseline, "issuecomment-9001",
            pass_hosts={"Codex"}, inherited_hosts={"ChatGPT Workspace"},
        )
        ancestor_source = self.source(
            self.proposed, "issuecomment-9312",
            self.baseline, "issuecomment-9001",
            compatibility="focused-pass:issuecomment-9312",
            affected_hosts=["Codex"],
        )
        self.assertEqual(
            self.controller._compatibility(ancestor_source, self.proposed),
            "focused-pass:issuecomment-9312",
        )

    def test_compatibility_dependencies_must_precede_consumer(self):
        late = self.add_observation(
            9320, self.baseline, self.legacy, "historical:BASELINE",
            pass_hosts=SUPPORTED_HOSTS,
        )
        dependent = self.add_observation(
            9321, self.proposed, self.baseline, "issuecomment-9320",
            pass_hosts={"Codex"}, inherited_hosts={"ChatGPT Workspace"},
        )
        source = self.source(
            self.proposed, "issuecomment-9321",
            self.baseline, "issuecomment-9320",
            compatibility="focused-pass:issuecomment-9321",
            affected_hosts=["Codex"],
        )
        late["created_at"] = late["updated_at"] = "2026-01-01T02:00:00Z"
        dependent["created_at"] = dependent["updated_at"] = "2026-01-01T01:00:00Z"
        with self.assertRaisesRegex(release.ReleaseError, "dependent observation"):
            self.controller._compatibility(source, self.proposed)
        late["created_at"] = late["updated_at"] = "2026-01-01T00:30:00Z"
        self.assertEqual(
            self.controller._compatibility(source, self.proposed),
            "focused-pass:issuecomment-9321",
        )
        late["created_at"] = late["updated_at"] = "2026-01-01T01:00:00Z"
        self.assertEqual(
            self.controller._compatibility(source, self.proposed),
            "focused-pass:issuecomment-9321",
        )
        late_identity = self.add_observation(
            9322, self.baseline, self.legacy, "historical:BASELINE",
            pass_hosts=SUPPORTED_HOSTS,
        )
        late_identity["created_at"] = late_identity["updated_at"] = "2026-01-01T01:00:00Z"
        dependent["body"] = dependent["body"].replace(
            "Baseline evidence: issuecomment-9320",
            "Baseline evidence: issuecomment-9322",
        )
        equal_source = self.source(
            self.proposed, "issuecomment-9321",
            self.baseline, "issuecomment-9322",
            compatibility="focused-pass:issuecomment-9321",
            affected_hosts=["Codex"],
        )
        with self.assertRaisesRegex(release.ReleaseError, "dependent observation"):
            self.controller._compatibility(equal_source, self.proposed)

    def test_focused_compatibility_uses_substantive_head_not_mechanical_head(self):
        self.add_observation(
            9330, self.proposed, self.baseline, "issuecomment-9001",
            pass_hosts={"Codex"}, inherited_hosts={"ChatGPT Workspace"},
        )
        mechanical_head = self.child(self.proposed, "mechanical successor")
        source = self.source(
            self.proposed, "issuecomment-9330",
            self.baseline, "issuecomment-9001",
            compatibility="focused-pass:issuecomment-9330",
            affected_hosts=["Codex"],
            head=mechanical_head,
            substantive_head=self.proposed,
        )
        self.assertEqual(
            self.controller._compatibility(source, mechanical_head),
            "focused-pass:issuecomment-9330",
        )
        self.add_observation(
            9331, mechanical_head, self.proposed, "issuecomment-9330",
            pass_hosts={"Codex"}, inherited_hosts={"ChatGPT Workspace"},
        )
        wrong = self.source(
            mechanical_head, "issuecomment-9331",
            self.baseline, "issuecomment-9001",
            compatibility="focused-pass:issuecomment-9331",
            affected_hosts=["Codex"],
            head=mechanical_head,
            substantive_head=self.proposed,
        )
        with self.assertRaisesRegex(release.ReleaseError, "final PR head"):
            self.controller._compatibility(wrong, mechanical_head)

    def protocol_two_source(self, *, number=3, head=None) -> tuple[str, dict]:
        head = head or self.child(self.main, "current five-Skill source")
        tree = self.git.tree(head)
        merged = self.git.commit_tree(
            tree, [self.main, head], "Owner-approved current integration",
        )
        self.git.run("update-ref", "refs/heads/main", merged)
        self.hub.prs[number] = {
            "number": number,
            "title": "Current implementation",
            "base": {"ref": "main", "sha": self.main},
            "head": {"sha": head},
            "merge_commit_sha": merged,
            "state": "closed",
            "merged_at": "2026-01-03T00:00:00Z",
            "merged_by": self.hub.owner,
            "user": {"login": "maintainer"},
            "body": "Current substantive PR",
        }
        self.hub.add_ci(number, head)
        evidence = {
            "acceptance_protocol": 2,
            "verdict": "READY",
            "base": self.main,
            "head": head,
            "tree": tree,
            "independent_review": "accepted",
            "orchestrator_inspection": "accepted",
            "required_ci": "passed",
            "checks": self.hub.checks[number],
            "mandatory_feedback": "resolved",
            "compatibility": "reuse",
            "compatibility_reference": self.baseline,
            "compatibility_reference_evidence": "issuecomment-9001",
            "compatibility_baseline": self.baseline,
            "compatibility_baseline_evidence": "issuecomment-9001",
            "affected_hosts": [],
            "inventory": release.CURRENT_INVENTORY,
            "threat_model_blob": self.git.blob_sha(
                head, "docs/THREAT_MODEL.md",
            ),
            "supersedes": [],
            "resolves": [],
        }
        comment = {
            "id": 8001,
            "user": {"id": release.OWNER_ID},
            "issue_url": f"https://api.github.com/repos/{self.hub.repository}/issues/{number}",
            "created_at": "2026-01-02T00:00:00Z",
            "updated_at": "2026-01-02T00:00:00Z",
            "body": "Accepted integration: " + json.dumps(evidence),
        }
        self.hub.issue_comments[number] = [comment]
        return merged, comment

    def add_post_merge_revocation(self, merged: str, acceptance: dict) -> dict:
        comment = {
            "id": 8002,
            "user": {"id": release.OWNER_ID},
            "issue_url": f"https://api.github.com/repos/{self.hub.repository}/issues/3",
            "created_at": "2026-01-04T00:00:00Z",
            "updated_at": "2026-01-04T00:00:00Z",
            "body": "Acceptance revocation: " + json.dumps({
                "acceptance": release._record_identity(acceptance),
                "base": self.main,
                "head": self.git.parents(merged)[1],
                "tree": self.git.tree(merged),
            }),
        }
        self.hub.issue_comments[3].append(comment)
        return comment

    def focused_substantive_source(self) -> tuple[str, str, dict, dict]:
        number = 3
        head = self.child(self.main, "focused five-Skill source")
        tree = self.git.tree(head)
        merged = self.git.commit_tree(
            tree, [self.main, head], "Owner-approved focused integration",
        )
        self.git.run("update-ref", "refs/heads/main", merged)
        self.hub.prs[number] = {
            "number": number,
            "title": "Focused five-Skill implementation",
            "base": {"ref": "main", "sha": self.main},
            "head": {"sha": head},
            "merge_commit_sha": merged,
            "state": "closed",
            "merged_at": "2026-01-03T00:00:00Z",
            "merged_by": self.hub.owner,
            "user": {"login": "maintainer"},
            "body": "Focused substantive PR",
        }
        self.hub.add_ci(number, head)
        self.add_observation(
            9330, head, self.baseline, "issuecomment-9001",
            pass_hosts={"Codex"}, inherited_hosts={"ChatGPT Workspace"},
        )
        evidence = {
            "acceptance_protocol": 2,
            "verdict": "READY",
            "base": self.main,
            "head": head,
            "tree": tree,
            "independent_review": "accepted",
            "orchestrator_inspection": "accepted",
            "required_ci": "passed",
            "checks": self.hub.checks[number],
            "mandatory_feedback": "resolved",
            "compatibility": "focused-pass:issuecomment-9330",
            "compatibility_reference": head,
            "compatibility_reference_evidence": "issuecomment-9330",
            "compatibility_baseline": self.baseline,
            "compatibility_baseline_evidence": "issuecomment-9001",
            "affected_hosts": ["Codex"],
            "inventory": release.CURRENT_INVENTORY,
            "threat_model_blob": self.git.blob_sha(head, "docs/THREAT_MODEL.md"),
            "supersedes": [],
            "resolves": [],
        }
        comment = {
            "id": 8401,
            "user": {"id": release.OWNER_ID},
            "issue_url": f"https://api.github.com/repos/{self.hub.repository}/issues/3",
            "created_at": "2026-01-02T00:00:00Z",
            "updated_at": "2026-01-02T00:00:00Z",
            "body": "Accepted integration: " + json.dumps(evidence),
        }
        self.hub.issue_comments[number] = [comment]
        return head, merged, evidence, comment

    def canonical_catalog_tag(self) -> str:
        return release._catalog_tag(release._load_catalog(self.git, "main"))

    def test_full_verifier_carries_substantive_focused_evidence_across_preparation(self):
        hub = self.hub
        head, merged, evidence, comment = self.focused_substantive_source()
        hub.start(44, "draft")
        with patch.dict(os.environ, {
            "RELEASE_APP_SLUG": "fixture", "RELEASE_APP_ID": "19",
        }):
            direct, direct_checks = release._verify_source_eligibility(
                self.git, hub, merged, merged, [release.CI_CONTEXT],
            )
            self.assertEqual(direct["number"], 3)
            self.assertEqual(direct["substantive_head"], head)
            self.assertEqual(direct["substantive_base"], self.main)
            self.assertEqual(direct_checks, hub.checks[3])
            self.assertEqual(
                self.controller._compatibility(direct, merged),
                "focused-pass:issuecomment-9330",
            )

        prepared = release.prepare_revisions(
            self.git, merged, merged, "1.1.0", hub.repository,
        )
        prep_number = 5
        check_run_id = 405
        hub.add_ci(prep_number, prepared.bridge_sha)
        hub.native[f"check-runs/{check_run_id}"] = {
            "id": check_run_id,
            "name": release.CHECK_NAME,
            "head_sha": prepared.candidate_sha,
            "app": {"id": 19},
            "status": "completed",
            "conclusion": "success",
            "details_url": release._run_url(hub.repository, "44"),
            "external_id": (
                f"release-preparation:44:v1.1.0:{prepared.bridge_sha}"
            ),
        }
        body = release.release_record_body(
            prepared, release.Version.parse("1.1.0"), prep_number,
            check_run_id, prepared.previous_tag,
            "focused-pass:issuecomment-9330", 3,
            [hub.checks[3][0]["link"]], hub.checks[3],
            hub.checks[prep_number], [release.CI_CONTEXT],
            hub.native["actions/runs/44"], release._record_identity(comment),
            threat_model_blob=self.git.blob_sha(
                prepared.candidate_sha, "docs/THREAT_MODEL.md",
            ),
            compatibility_reference=head,
            compatibility_reference_evidence="issuecomment-9330",
            compatibility_baseline=self.baseline,
            compatibility_baseline_evidence="issuecomment-9001",
        )
        prep_merge = self.git.commit_tree(
            self.git.tree(prepared.bridge_sha),
            [prepared.base_sha, prepared.bridge_sha],
            body + "\n" + release._seal(body),
        )
        hub.prs[prep_number] = {
            "number": prep_number,
            "title": "chore(release): prepare v1.1.0",
            "base": {"ref": "main", "sha": prepared.base_sha},
            "head": {"sha": prepared.bridge_sha},
            "merge_commit_sha": prep_merge,
            "state": "closed",
            "merged_at": "2026-01-04T00:00:00Z",
            "merged_by": {"id": 41898282},
            "user": {"login": "fixture[bot]"},
            "body": body,
        }
        with patch.dict(os.environ, {
            "RELEASE_APP_SLUG": "fixture", "RELEASE_APP_ID": "19",
        }):
            source, checks = release._verify_source_eligibility(
                self.git, hub, prep_merge, prep_merge, [release.CI_CONTEXT],
            )
            self.assertEqual(source["number"], prep_number)
            self.assertEqual(source["head"]["sha"], prepared.bridge_sha)
            self.assertEqual(source["substantive_head"], head)
            self.assertEqual(source["substantive_base"], self.main)
            self.assertEqual(checks, hub.checks[prep_number])
            self.assertEqual(
                self.controller._compatibility(source, prep_merge),
                "focused-pass:issuecomment-9330",
            )

        self.add_observation(
            9331, prepared.bridge_sha, self.baseline, "issuecomment-9001",
            pass_hosts={"Codex"}, inherited_hosts={"ChatGPT Workspace"},
        )
        substituted_evidence = dict(evidence)
        substituted_evidence.update(
            compatibility="focused-pass:issuecomment-9331",
            compatibility_reference=prepared.bridge_sha,
            compatibility_reference_evidence="issuecomment-9331",
        )
        hub.issue_comments[3] = [{
            **comment,
            "body": "Accepted integration: " + json.dumps(substituted_evidence),
        }]
        with patch.dict(os.environ, {
            "RELEASE_APP_SLUG": "fixture", "RELEASE_APP_ID": "19",
        }):
            wrong, _ = release._verify_source_eligibility(
                self.git, hub, prep_merge, prep_merge, [release.CI_CONTEXT],
            )
            with self.assertRaisesRegex(
                release.ReleaseError,
                "Focused compatibility must qualify the final PR head",
            ):
                self.controller._compatibility(wrong, prep_merge)

    def test_full_verifier_carries_substantive_focused_evidence_across_catalog(self):
        hub = self.hub
        head, merged, evidence, comment = self.focused_substantive_source()
        hub.start(45, "publish")
        self.git.run("tag", "v1.1.0", head)
        catalog = release._load_catalog(self.git, merged)
        updated = release.catalog_with_release(
            catalog, hub.repository, release.Version.parse("1.1.0"), "v1.1.0",
        )
        tree = self.git.write_tree(merged, {
            release.CATALOG: (json.dumps(updated, indent=2) + "\n").encode(),
        })
        pr_head = self.git.commit_tree(tree, [merged], "Catalog promotion v1.1.0")
        hub.add_ci(6, pr_head)
        run = hub.native["actions/runs/45"]
        actor = {
            "route": "GITHUB_TOKEN controller",
            "authorization_check": 402,
            "id": release.OWNER_ID,
            "triggering_actor_id": release.OWNER_ID,
            "run_id": "45",
            "controller_sha": run["head_sha"],
            "run_attempt": 1,
        }
        hub.native["check-runs/402"] = {
            "id": 402,
            "head_sha": head,
            "name": release.PUBLICATION_CHECK,
            "app": {"id": 19},
            "status": "completed",
            "conclusion": "success",
            "external_id": (
                release._publication_key({
                    "release_id": 2, "tag": "v1.1.0", "target": head,
                }) + "45:" + run["head_sha"]
            ),
            "details_url": release._run_url(hub.repository, "45"),
        }
        data = {
            "base": merged,
            "head": pr_head,
            "tree": tree,
            "checks": hub.checks[6],
            "release_id": 2,
            "tag": "v1.1.0",
            "preparation_pr": 5,
            "preparation_check": 405,
            "target": head,
            "publication": actor,
        }
        body = (
            "Catalog promotion\n\n" + release.PROMOTION_MARKER
            + json.dumps(data, sort_keys=True)
        )
        merge = self.git.commit_tree(
            tree, [merged, pr_head], body + "\n" + release._seal(body),
        )
        hub.prs[6] = {
            "number": 6,
            "title": "chore(catalog): promote v1.1.0",
            "base": {"ref": "main", "sha": merged},
            "head": {"sha": pr_head},
            "merge_commit_sha": merge,
            "state": "closed",
            "merged_at": "2026-01-05T00:00:00Z",
            "merged_by": {"id": 41898282},
            "user": {"login": "fixture[bot]"},
            "body": body,
        }
        hub.releases[2] = {
            "id": 2,
            "tag_name": "v1.1.0",
            "draft": False,
            "immutable": True,
            "prerelease": False,
        }
        with patch.dict(os.environ, {
            "RELEASE_APP_SLUG": "fixture", "RELEASE_APP_ID": "19",
        }):
            source, _ = release._verify_source_eligibility(
                self.git, hub, merge, merge, [release.CI_CONTEXT],
            )
            self.assertEqual(source["number"], 6)
            self.assertEqual(source["head"]["sha"], pr_head)
            self.assertEqual(source["substantive_head"], head)
            self.assertEqual(source["substantive_base"], self.main)
            self.assertEqual(
                self.controller._compatibility(source, merge),
                "focused-pass:issuecomment-9330",
            )

    def prepared_focused_draft(self) -> tuple[str, dict, dict]:
        merged, acceptance = self.protocol_two_source()
        self.hub.start(44, "draft")
        draft = self.controller.prepare("1.1.0", merged, "draft")
        self.assertTrue(draft["draft"])
        return merged, acceptance, release.parse_release_record(draft["body"])

    def test_late_compatibility_hold_after_new_authorization_blocks_publication(self):
        hub = self.hub
        merged, _, record = self.prepared_focused_draft()
        hub.start(45, "publish")
        original = release._publication_evidence

        def inject_hold(*args, **kwargs):
            result = original(*args, **kwargs)
            if kwargs.get("created"):
                os.environ["RELEASE_COMPATIBILITY_HOLD"] = "late Codex failure"
            return result

        with patch.object(
            release, "_publication_evidence", side_effect=inject_hold,
        ), patch.object(hub, "publish", wraps=hub.publish) as publish:
            with self.assertRaisesRegex(
                release.ReleaseError, "Outstanding host compatibility evidence",
            ):
                self.controller.prepare("1.1.0", merged, "publish")
        publish.assert_not_called()
        self.assertTrue(hub.releases[2]["draft"])
        data = {
            "release_id": 2, "tag": "v1.1.0",
            "target": record["candidate_sha"],
        }
        checks = release._publication_checks(hub, data)
        self.assertEqual(len(checks), 1)
        authorization = checks[0]["id"]
        hub.start(46, "publish")
        os.environ["RELEASE_COMPATIBILITY_HOLD"] = ""
        with patch.object(hub, "publish", wraps=hub.publish) as retried:
            published = self.controller.prepare("1.1.0", merged, "publish")
        retried.assert_called_once()
        self.assertEqual(
            published["publication_actor"]["authorization_check"], authorization,
        )
        self.assertFalse(hub.releases[2]["draft"])
        self.assertEqual(len(release._publication_checks(hub, data)), 1)

    def test_late_compatibility_hold_after_existing_authorization_blocks_publication(self):
        hub = self.hub
        merged, _, record = self.prepared_focused_draft()
        hub.start(45, "publish")
        with patch.object(
            hub, "publish", side_effect=release.ReleaseError("lost before PATCH"),
        ):
            with self.assertRaisesRegex(release.ReleaseError, "lost before PATCH"):
                self.controller.prepare("1.1.0", merged, "publish")
        self.assertTrue(hub.releases[2]["draft"])
        data = {
            "release_id": 2, "tag": "v1.1.0",
            "target": record["candidate_sha"],
        }
        checks = release._publication_checks(hub, data)
        self.assertEqual(len(checks), 1)
        authorization = checks[0]["id"]
        hub.start(46, "publish")
        original = self.controller._before_release
        calls = []

        def hold_after_first_check(*args, **kwargs):
            result = original(*args, **kwargs)
            if not calls:
                calls.append(True)
                os.environ["RELEASE_COMPATIBILITY_HOLD"] = "late existing hold"
            return result

        with patch.object(
            self.controller, "_before_release", side_effect=hold_after_first_check,
        ), patch.object(hub, "publish", wraps=hub.publish) as publish:
            with self.assertRaisesRegex(
                release.ReleaseError, "Outstanding host compatibility evidence",
            ):
                self.controller.prepare("1.1.0", merged, "publish")
        publish.assert_not_called()
        self.assertTrue(hub.releases[2]["draft"])
        self.assertEqual(
            [item["id"] for item in release._publication_checks(hub, data)],
            [authorization],
        )
        hub.start(47, "publish")
        os.environ["RELEASE_COMPATIBILITY_HOLD"] = ""
        with patch.object(hub, "publish", wraps=hub.publish) as retried:
            published = self.controller.prepare("1.1.0", merged, "publish")
        retried.assert_called_once()
        self.assertEqual(
            published["publication_actor"]["authorization_check"], authorization,
        )

    def test_late_post_merge_revocation_blocks_before_publication_patch(self):
        hub = self.hub
        merged, acceptance, record = self.prepared_focused_draft()
        hub.start(45, "publish")
        original = self.controller._before_release
        revoked = []

        def revoke_after_first_check(*args, **kwargs):
            result = original(*args, **kwargs)
            if not revoked:
                revoked.append(
                    self.add_post_merge_revocation(merged, acceptance)
                )
            return result

        with patch.object(
            self.controller, "_before_release", side_effect=revoke_after_first_check,
        ), patch.object(hub, "publish", wraps=hub.publish) as publish:
            with self.assertRaisesRegex(release.ReleaseError, "Post-merge revocation"):
                self.controller.prepare("1.1.0", merged, "publish")
        publish.assert_not_called()
        self.assertEqual(len(revoked), 1)
        self.assertTrue(hub.releases[2]["draft"])
        data = {
            "release_id": 2, "tag": "v1.1.0",
            "target": record["candidate_sha"],
        }
        self.assertEqual(len(release._publication_checks(hub, data)), 1)

    def test_source_reader_rejects_wrapped_vetoes_before_discarding_comments(self):
        merged, acceptance = self.protocol_two_source()
        self.hub.start(44, "draft")

        def source(*comments):
            self.hub.issue_comments[3] = list(comments)
            return release._verify_source_eligibility(
                self.git, self.hub, merged, merged, [release.CI_CONTEXT],
            )[0]

        for prose in ("", "Reviewed the integration.\n"):
            ready = dict(acceptance, body=prose + acceptance["body"])
            self.assertEqual(source(ready)["acceptance"], release._record_identity(ready))

        target = dict(base=self.main, head=self.git.parents(merged)[1], tree=self.git.tree(merged))
        for marker in ("Integration hold", "Acceptance revocation"):
            payload = dict(target)
            if marker == "Acceptance revocation":
                payload["acceptance"] = release._record_identity(acceptance)
            veto = dict(acceptance, id=8002, created_at="2026-01-04T00:00:00Z",
                        updated_at="2026-01-04T00:00:00Z", body=marker + ": " + json.dumps(payload))
            with self.assertRaisesRegex(release.ReleaseError, "Post-merge"):
                source(acceptance, veto)
            for split in (marker.replace(" ", "\n"), marker + "\n", marker.replace(" ", "\r\n> ")):
                body = split + ": " + json.dumps(payload)
                edited = dict(veto, updated_at="2026-01-05T00:00:00Z", body=body)
                with self.subTest(marker=split), self.assertRaisesRegex(release.ReleaseError, "edited.*8002"):
                    source(acceptance, edited)
                with self.assertRaisesRegex(release.ReleaseError, "marker"):
                    source(acceptance, dict(veto, body=body))
                with self.assertRaisesRegex(release.ReleaseError, "marker"):
                    source(dict(acceptance, body=acceptance["body"] + "\n" + body))
                for foreign in (dict(edited, user={"id": 1}), dict(edited, issue_url="other")):
                    self.assertEqual(source(acceptance, foreign)["acceptance"],
                                     release._record_identity(acceptance))

    def test_source_cannot_discard_a_revocation_edited_into_prose(self):
        merged, ready = self.protocol_two_source()
        self.hub.start(44, "draft")
        veto = self.add_post_merge_revocation(merged, ready)

        def verify(comment):
            self.hub.issue_comments[3] = [ready, comment]
            return release._verify_source_eligibility(
                self.git, self.hub, merged, merged, [release.CI_CONTEXT],
            )[0]["acceptance"]

        with self.assertRaisesRegex(release.ReleaseError, "Post-merge revocation"):
            verify(veto)
        for body in ("Ordinary note.", veto["body"].split(": ", 1)[1]):
            edited = dict(veto, body=body, updated_at="2026-01-05T00:00:00Z")
            with self.subTest(body=body), self.assertRaisesRegex(release.ReleaseError, "original scope"):
                verify(edited)
            for unrelated in (dict(edited, user={"id": 123}), dict(edited, issue_url="other")):
                self.assertEqual(verify(unrelated), release._record_identity(ready))
        self.assertEqual(verify(dict(veto, body="Ordinary note.")), release._record_identity(ready))

    def test_revocation_edited_into_obsolete_acceptance_blocks_publication(self):
        merged, ready = self.protocol_two_source()
        self.hub.start(44, "publish")
        veto = self.add_post_merge_revocation(merged, ready)
        for head in (self.git.parents(merged)[1], self.legacy):
            old = {
                "base": self.legacy if head != self.legacy else self.git.parents(head)[0],
                "head": head, "tree": self.git.tree(head), "verdict": "READY",
                "independent_review": "accepted", "orchestrator_inspection": "accepted",
                "required_ci": "passed", "checks": [{"name": release.CI_CONTEXT}],
                "compatibility": "reuse",
            }
            veto.update(body="Accepted integration: " + json.dumps(old),
                        updated_at="2026-01-05T00:00:00Z")
            with self.subTest(head=head), patch.object(self.hub, "publish") as publish:
                with self.assertRaisesRegex(release.ReleaseError, "edited.*8002"):
                    release._verify_source_eligibility(
                        self.git, self.hub, merged, merged, [release.CI_CONTEXT],
                    )
                with self.assertRaisesRegex(release.ReleaseError, "edited.*8002"):
                    self.controller.prepare("1.1.0", merged, "publish")
                publish.assert_not_called()
                self.assertEqual(self.canonical_catalog_tag(), "v1.0.0")

    def test_edited_hold_cannot_leave_a_source_eligible_by_changing_target(self):
        merged, acceptance = self.protocol_two_source()
        self.hub.start(44, "draft")
        target = dict(base=self.main, head=self.git.parents(merged)[1], tree=self.git.tree(merged))
        for field in target:
            hold = dict(acceptance, id=8002, updated_at="2026-01-04T00:00:00Z",
                        body="Integration hold: " + json.dumps({**target, field: "a" * 40}))
            self.hub.issue_comments[3] = [acceptance, hold]
            with self.subTest(field=field), self.assertRaisesRegex(release.ReleaseError, "edited"):
                release._verify_source_eligibility(
                    self.git, self.hub, merged, merged, [release.CI_CONTEXT],
                )

        for prefix in (" ", "- ", "> ", "Details follow.\n"):
            hold = dict(acceptance, id=8002, updated_at="2026-01-04T00:00:00Z",
                        body=prefix + "Integration hold: " + json.dumps(target))
            self.hub.issue_comments[3] = [acceptance, hold]
            with self.subTest(prefix=prefix), self.assertRaisesRegex(
                    release.ReleaseError, "marker|edited"):
                release._verify_source_eligibility(
                    self.git, self.hub, merged, merged, [release.CI_CONTEXT],
                )
        duplicate = json.loads(acceptance["body"].split(": ", 1)[1])
        duplicate.update(base="a" * 40, acceptance_protocol="2")
        self.hub.issue_comments[3] = [acceptance, dict(
            acceptance, id=8003, updated_at="2026-01-04T00:00:00Z",
            body="Accepted integration: " + json.dumps(duplicate),
        )]
        with self.assertRaisesRegex(release.ReleaseError, "edited"):
            release._verify_source_eligibility(
                self.git, self.hub, merged, merged, [release.CI_CONTEXT],
            )

    def pending_source(self, *, transition=False):
        if transition:
            self.main = self.legacy
            merged, ready = self.protocol_two_source(head=self.baseline)
        else:
            merged, ready = self.protocol_two_source()
        evidence = json.loads(ready["body"].split(": ", 1)[1])
        evidence.update(compatibility="production-pending",
                        compatibility_reference=evidence["head"], compatibility_baseline=self.main,
                        compatibility_reference_evidence="production-pending",
                        compatibility_baseline_evidence="production-pending",
                        affected_hosts=sorted(SUPPORTED_HOSTS) if transition else [])
        ready["body"] = "Accepted integration: " + json.dumps(evidence)
        self.hub.issue_comments[59] = []
        return merged, ready

    def production_observation(self, item, host, result, number, when="2026-01-07T00:00:00Z"):
        return {
            "id": number, "user": self.hub.owner, "created_at": when, "updated_at": when,
            "issue_url": f"https://api.github.com/repos/{self.hub.repository}/issues/59",
            "body": "Production discovery: " + json.dumps({
                "release_id": item["id"], "tag": item["tag_name"], "target": item["resolved_target_sha"],
                "catalog_merge": self.git.resolve("main"), "inventory": release.CURRENT_INVENTORY,
                "skills": list(release.SKILLS), "host": host, "method": "manual-refresh",
                "result": result, "limits": "No automatic update observation",
            }),
        }

    def test_production_observation_requires_exact_host_inventory_and_owner(self):
        item = {"id": 2, "tag_name": "v1.1.0", "resolved_target_sha": self.baseline}
        row = self.production_observation(item, "Codex", "PASS", 57)
        prefix = "Production discovery: "
        data = json.loads(row["body"].removeprefix(prefix))
        for change in ({"inventory": "three-v1"}, {"skills": list(release.LEGACY_SKILLS)},
                       {"host": "unknown"}, {"method": "fixture"}, {"result": "pass"},
                       {"limits": ""}, {"release_id": True}, {"target": "abc"},
                       {"catalog_merge": "head"}, {"published_host_checks": {}}):
            self.hub.issue_comments[59] = [dict(row, body=prefix + json.dumps(dict(data, **change)))]
            with self.subTest(change=change), self.assertRaisesRegex(release.ReleaseError, "Invalid production"):
                self.controller._production_history()
        for body in ("- " + row["body"], row["body"] + "\n" + row["body"],
                     row["body"][:-1] + ', "result": "FAIL"}'):
            self.hub.issue_comments[59] = [dict(row, body=body)]
            with self.subTest(body=body), self.assertRaises(release.ReleaseError):
                self.controller._production_history()
        self.hub.issue_comments[59] = [
            dict(row, user={"id": 1}), dict(row, issue_url="another issue"), dict(row, body="Note"),
        ]
        self.assertEqual(self.controller._production_history(), ([], [], []))

    def test_edited_production_evidence_needs_exact_forward_reconciliation(self):
        hub = self.hub
        initial, _ = self.pending_source(transition=True)
        hub.start(44, "publish")
        first = self.controller.prepare("1.1.0", initial, "publish")
        hub.prs[5]["merged_at"] = "2026-01-06T00:00:00Z"
        self.main = self.git.resolve("main")
        corrective_head = self.child(self.main, "Forward host correction")
        corrected, approval = self.protocol_two_source(number=6, head=corrective_head)
        hub.prs[6]["merged_at"] = "2026-01-09T00:00:00Z"
        evidence = json.loads(approval["body"].split(": ", 1)[1])
        evidence.update(compatibility="production-pending",
                        compatibility_reference=corrective_head, compatibility_baseline=self.main,
                        compatibility_reference_evidence="production-pending",
                        compatibility_baseline_evidence="production-pending",
                        affected_hosts=sorted(SUPPORTED_HOSTS))
        accepted = "2026-01-08T00:00:00Z"
        approval.update(id=8006, created_at=accepted, updated_at=accepted,
                        body="Accepted integration: " + json.dumps(evidence))
        hub.start(45, "publish")
        source, _ = release._verify_source_eligibility(
            self.git, hub, corrected, corrected, [release.CI_CONTEXT])
        record = dict(version="v1.2.0", candidate_sha="c" * 40, compatibility="production-pending")
        note = dict(self.production_observation(first, "Codex", "PASS", 8888),
                    body="Ordinary operator note.", updated_at="2026-01-07T00:10:00Z")
        erased = self.production_observation(first, "Codex", "FAIL", 8889)
        observed = self.production_observation(first, "Codex", "FAIL", 8890, "2026-01-07T00:16:00Z")
        later = self.production_observation(first, "Codex", "PASS", 8891, "2026-01-07T00:17:00Z")
        hub.issue_comments[59] = [erased, observed, later]
        with self.assertRaisesRegex(release.ReleaseError, "Stop distribution"):
            self.controller._check_promotion(first, [release.CI_CONTEXT])
        erased.update(body="Replaced", updated_at="2026-01-07T00:20:00Z")
        issued = "2026-01-07T01:00:00Z"
        expected = {
            "decision": "RECONCILE_FORWARD", "edit": release._record_identity(note),
            "updated_at": note["updated_at"], "release_id": first["id"], "tag": "v1.1.0",
            "target": first["resolved_target_sha"], "catalog_merge": self.main,
            "version": "v1.2.0", "base": self.main, "head": corrective_head,
            "tree": self.git.tree(corrective_head), "affected_hosts": ["ChatGPT Workspace", "Codex"],
        }

        def decision(number=9000, **changes):
            return dict(note, id=number, created_at=issued, updated_at=issued,
                        body="Production edit reconciliation: " + json.dumps(dict(expected, **changes)))

        def blocked(rows, identity=source, number=8888):
            hub.issue_comments[59] = rows
            with self.assertRaisesRegex(release.ReleaseError, f"edited production evidence {number}"):
                self.controller._production_results(record, identity, corrected)

        grant = decision()
        blocked([note, observed, later])
        for field in expected:
            with self.subTest(field=field):
                blocked([note, decision(**{field: "wrong"})])
        for invalid in (dict(grant, user={"id": 1}), dict(grant, issue_url="other"),
                        dict(grant, updated_at=accepted),
                        dict(grant, created_at=accepted, updated_at=accepted),
                        dict(grant, created_at=note["updated_at"], updated_at=note["updated_at"]),
                        dict(grant, body=grant["body"][:-1] + ', "version": "v1.2.0"}')):
            with self.subTest(invalid=invalid):
                blocked([note, invalid])
        blocked([note, grant], dict(source, affected_hosts=["Codex"]))
        blocked([dict(note, body="Changed again"), grant])
        blocked([dict(note, updated_at="2026-01-07T00:30:00Z"), grant])
        blocked([note, grant, erased], number=8889)
        hub.issue_comments[59] = [note, grant, erased, observed, later, decision(
            9001, edit=release._record_identity(erased), updated_at=erased["updated_at"])]
        publish, merge = hub.publish, hub.merge_pull_request

        def publish_later(number):
            publish(number)
            hub.releases[number]["published_at"] = "2026-01-10T00:00:00Z"
            return hub.releases[number].copy()

        def merge_later(number, *args):
            reply = merge(number, *args)
            hub.prs[number]["merged_at"] = "2026-01-11T00:00:00Z"
            return reply

        with patch.object(hub, "publish", side_effect=publish_later) as publications, patch.object(
                hub, "merge_pull_request", side_effect=merge_later):
            with patch.dict(os.environ, RELEASE_COMPATIBILITY_HOLD="independent"):
                with self.assertRaisesRegex(release.ReleaseError, "Outstanding host"):
                    self.controller.prepare("1.2.0", corrected, "publish")
            publications.assert_not_called()
            for run in (46, 47):
                hub.start(run, "publish")
                item = self.controller.prepare("1.2.0", corrected, "publish")
                self.assertEqual(item["production_discovery"], dict.fromkeys(SUPPORTED_HOSTS, "UNVERIFIED"))
                self.assertEqual(self.canonical_catalog_tag(), "v1.2.0")
            publications.assert_called_once_with(3)
            note["updated_at"] = "2026-01-12T00:00:00Z"
            with self.assertRaisesRegex(release.ReleaseError, "edited production evidence 8888"):
                self.controller._check_promotion(item, [release.CI_CONTEXT])

    def test_production_transition_without_live_discovery(self):
        merged, ready = self.pending_source(transition=True)
        hub = self.hub
        hub.start(44, "publish")
        item = self.controller.prepare("1.1.0", merged, "publish")
        self.assertEqual(self.canonical_catalog_tag(), "v1.1.0")
        record = release.parse_release_record(item["body"])
        self.assertEqual(record["source_acceptance"], release._record_identity(ready))
        self.assertEqual(record["compatibility"], "production-pending")
        self.assertEqual(item["production_discovery"], dict.fromkeys(SUPPORTED_HOSTS, "UNVERIFIED"))
        for change in ({"compatibility": "PASS"}, {"compatibility": release.COMPATIBILITY_DISPOSITION},
                       {"compatibility_reference_evidence": "issuecomment-42"},
                       {"source_acceptance": "unsigned"}):
            with self.subTest(change=change), self.assertRaises(release.ReleaseError):
                release.parse_release_record(serialize_record("v2", dict(record, **change)))

        hub.prs[5]["merged_at"] = "2026-01-06T00:00:00Z"
        def check():
            self.controller._check_promotion(item, [release.CI_CONTEXT])
            return item["production_discovery"]

        results = hub.issue_comments[59]
        results.append(self.production_observation(item, "Codex", "PASS", 51, hub.prs[5]["merged_at"]))
        self.assertEqual(check()["Codex"], "UNVERIFIED")
        results.append(self.production_observation(item, "ChatGPT Workspace", "PASS", 52))
        self.assertEqual(check(), {"Codex": "UNVERIFIED", "ChatGPT Workspace": "PASS"})
        results.append(self.production_observation(item, "Codex", "FAIL", 53))
        results.append(self.production_observation(item, "Codex", "PASS", 54))
        with self.assertRaisesRegex(release.ReleaseError, "Stop distribution"):
            check()

        # An unrelated PR reformats the catalog without changing the selected source.
        selection = self.git.resolve("main")
        catalog = release._load_catalog(self.git, selection)
        def catalog_edit(content):
            tree = self.git.write_tree(selection, {release.CATALOG: json.dumps(content).encode()})
            head = self.git.commit_tree(tree, [selection], "Catalog edit")
            return self.git.commit_tree(tree, [selection, head], "Reviewed catalog edit")

        formatted = catalog_edit(catalog)
        self.assertEqual(self.controller._production_selection(formatted, item)[0], selection)
        altered = json.loads(json.dumps(catalog))
        release._catalog_source(altered)["url"] = "https://example.invalid/substitution"
        with self.assertRaisesRegex(release.ReleaseError, "source changed"):
            self.controller._production_selection(catalog_edit(altered), item)
        with patch.dict(hub.prs[5], body=hub.prs[5]["body"] + " changed"):
            with self.assertRaisesRegex(release.ReleaseError, "Unverified production selection"):
                self.controller._production_selection(formatted, item)
        self.main = formatted
        self.git.run("update-ref", "refs/heads/main", formatted)
        corrected_head = self.child(self.main, "Codex correction")
        corrected, approval = self.protocol_two_source(number=6, head=corrected_head)
        hub.prs[6]["merged_at"] = "2026-01-09T00:00:00Z"
        evidence = json.loads(approval["body"].split(": ", 1)[1])
        evidence.update(compatibility="production-pending", checks=hub.checks[6],
                        compatibility_reference=evidence["head"], compatibility_baseline=self.main,
                        compatibility_reference_evidence="production-pending",
                        compatibility_baseline_evidence="production-pending", affected_hosts=["Codex"])
        approval.update(id=8006,
                        created_at="2026-01-08T00:00:00Z", updated_at="2026-01-08T00:00:00Z",
                        body="Accepted integration: " + json.dumps(evidence))
        hub.start(45, "publish")
        publish = hub.publish
        def publish_later(number):
            publish(number)
            hub.releases[number]["published_at"] = "2026-01-10T00:00:00Z"
            return hub.releases[number].copy()

        merge = hub.merge_pull_request
        def merge_later(number, *args):
            response = merge(number, *args)
            hub.prs[number]["merged_at"] = "2026-01-11T00:00:00Z"
            return response

        with patch.object(hub, "publish", side_effect=publish_later), patch.object(
                hub, "merge_pull_request", side_effect=merge_later):
            newer = self.controller.prepare("1.2.0", corrected, "publish")
        self.assertEqual(self.canonical_catalog_tag(), "v1.2.0")
        self.assertEqual(newer["production_discovery"],
                         {"Codex": "UNVERIFIED", "ChatGPT Workspace": "REUSED v1.1.0"})
        results.append(self.production_observation(newer, "Codex", "PASS", 55, "2026-01-12T00:00:00Z"))
        self.controller._check_promotion(newer, [release.CI_CONTEXT])
        self.assertEqual(newer["production_discovery"]["Codex"], "PASS")
        # A later reader cannot ignore a possible veto between the selected releases.
        erased = dict(results[2], body="Replaced", updated_at="2026-01-08T00:00:00Z")
        with patch.dict(hub.issue_comments, {59: [results[1], erased]}):
            with self.assertRaisesRegex(release.ReleaseError, "edited production evidence 53"):
                self.controller._check_promotion(newer, [release.CI_CONTEXT])
        late = dict(results[2], created_at="2026-01-11T00:00:00Z", updated_at="2026-01-11T00:00:00Z")
        with patch.dict(hub.issue_comments, {59: [late]}):
            with self.assertRaisesRegex(release.ReleaseError, "fresh readiness"):
                self.controller._check_promotion(newer, [release.CI_CONTEXT])
            for lost in (False, True):
                with self.subTest(lost=lost), self.assertRaisesRegex(
                        release.ReleaseError, "observed selection v1.2.0.*fresh readiness"):
                    self.controller._reconcile_catalog(
                        newer, [release.CI_CONTEXT], 8,
                        error=release.ReleaseError("lost reply") if lost else None,
                        merged={"sha": self.git.resolve("main")},
                        expected=release._load_catalog(self.git, "main"),
                        parents=self.git.parents(self.git.resolve("main")), tree=self.git.tree("main"),
                        seal=release._seal(hub.prs[8]["body"]),
                    )

        # Release C cannot wash away a failure that arrived while B replaced A.
        main = self.git.resolve("main")
        candidate = dict(newer["preparation_record"], version="v1.3.0", candidate_sha="c" * 40)
        prior_source = dict(affected_hosts=["Codex"], acceptance_created_at="2026-01-08T00:00:00Z")
        omitted = dict(affected_hosts=[], acceptance_created_at="2026-01-13T00:00:00Z")
        forward = dict(omitted, affected_hosts=["Codex"])
        with patch.dict(hub.issue_comments, {59: [late]}):
            for invalid in (prior_source, omitted):
                for published in (None, {"id": 4}):
                    with self.subTest(source=invalid, published=published), self.assertRaisesRegex(
                            release.ReleaseError, "fresh readiness"):
                        self.controller._production_results(candidate, invalid, main, published)
            self.assertEqual(self.controller._production_results(candidate, forward, main)["Codex"],
                             "UNVERIFIED")
        # B did cover the original, earlier failure. Ordinary C may proceed.
        self.assertEqual(self.controller._production_results(candidate, omitted, main)["Codex"],
                         "UNVERIFIED")

    def test_production_failure_blocks_historical_publication_without_environment_hold(self):
        merged, _ = self.protocol_two_source()
        hub = self.hub
        hub.start(44, "publish")
        outgoing = dict(hub.releases[1], resolved_target_sha=hub.resolve_tag("v1.0.0"))
        hub.issue_comments[59] = [self.production_observation(outgoing, "Codex", "FAIL", 56)]
        with patch.object(hub, "publish") as publish:
            with self.assertRaisesRegex(release.ReleaseError, "fresh readiness"):
                self.controller.prepare("1.1.0", merged, "publish")
            publish.assert_not_called()
        self.assertEqual(self.canonical_catalog_tag(), "v1.0.0")

    def test_pending_replay_authenticates_catalog_after_lost_reply_without_observations(self):
        merged, _ = self.pending_source()
        hub = self.hub
        hub.start(44, "publish")
        merge = hub.merge_pull_request

        def lost(number, *args):
            reply = merge(number, *args)
            if hub.prs[number]["title"].startswith("chore(catalog)"):
                hub.prs[number]["merged_at"] = "2026-01-06T00:00:00Z"
                raise release.ReleaseError("lost reply")
            return reply

        with patch.object(hub, "merge_pull_request", side_effect=lost):
            with self.assertRaisesRegex(release.ReleaseError, "observed selection v1.1.0.*lost reply"):
                self.controller.prepare("1.1.0", merged, "publish")
        self.assertEqual(hub.issue_comments[59], [])
        self.assertEqual(self.canonical_catalog_tag(), "v1.1.0")
        hub.start(45, "publish")
        with patch.object(hub, "merge_pull_request", side_effect=AssertionError("Merged twice")), \
                patch.object(hub, "publish", side_effect=AssertionError("Published twice")):
            pr = hub.prs[5]
            with patch.dict(pr, body=pr["body"] + " altered"):
                with self.assertRaisesRegex(release.ReleaseError, "observed selection v1.1.0.*Unverified"):
                    self.controller.prepare("1.1.0", merged, "publish")
            item = self.controller.prepare("1.1.0", merged, "publish")
            self.assertEqual(item["production_discovery"], dict.fromkeys(SUPPORTED_HOSTS, "UNVERIFIED"))
        self.assertEqual(len(hub.prs), 5)

    def test_production_pending_ordinary_release_and_fatal_gate(self):
        merged, _ = self.pending_source()
        hub = self.hub
        hub.start(44, "publish")
        with patch.dict(os.environ, RELEASE_COMPATIBILITY_HOLD="reported failure"):
            with self.assertRaisesRegex(release.ReleaseError, "Outstanding host"):
                self.controller.prepare("1.1.0", merged, "publish")
        self.assertTrue(hub.releases[2]["draft"])
        self.assertEqual(self.canonical_catalog_tag(), "v1.0.0")
        hub.start(45, "publish")
        item = self.controller.prepare("1.1.0", merged, "publish")
        self.assertEqual(self.canonical_catalog_tag(), "v1.1.0")
        self.assertEqual(item["production_discovery"], dict.fromkeys(SUPPORTED_HOSTS, "UNVERIFIED"))

    def require_published_check(self):
        _, merged, evidence, comment = self.focused_substantive_source()
        evidence["published_host_checks"] = {"Codex": "tag-install"}
        comment["body"] = "Accepted integration: " + json.dumps(evidence)
        return merged

    def published_pass(self):
        item = self.hub.releases[2]
        return {
            "id": 9510, "user": self.hub.owner,
            "issue_url": f"https://api.github.com/repos/{self.hub.repository}/issues/59",
            "created_at": "2026-01-06T00:00:00Z", "updated_at": "2026-01-06T00:00:00Z",
            "body": "Published host check: " + json.dumps({
                "release_id": 2, "tag": item["tag_name"], "target": item["target_commitish"],
                "host": "Codex", "check": "tag-install", "result": "PASS",
            }),
        }

    def test_published_check_gates_promotion_and_exact_recovery(self):
        merged = self.require_published_check()
        hub = self.hub
        hub.start(44, "publish")
        with patch.object(hub, "publish", wraps=hub.publish) as publish:
            with self.assertRaisesRegex(release.ReleaseError, "Codex.*tag-install"):
                self.controller.prepare("1.1.0", merged, "publish")
            self.assertFalse(hub.releases[2]["draft"])
            self.assertEqual(self.canonical_catalog_tag(), "v1.0.0")
            self.assertFalse(any("chore(catalog)" in pr["title"] for pr in hub.prs.values()))
            valid = self.published_pass()
            published = dict(hub.releases[2], resolved_target_sha=hub.resolve_tag("v1.1.0"))
            for field, replacement in (
                ("release_id", 4), ("target", "b" * 40), ("tag", "v1.2.0"),
                ("host", "ChatGPT Workspace"), ("check", "discovery"), ("result", "FAIL"),
            ):
                payload = json.loads(valid["body"].split(": ", 1)[1])
                payload[field] = replacement
                wrong = dict(valid, body="Published host check: " + json.dumps(payload))
                hub.issue_comments[59] = [wrong]
                with self.subTest(field=field), self.assertRaisesRegex(
                        release.ReleaseError, "Codex.*tag-install"):
                    self.controller._check_published_hosts(published, {"Codex": "tag-install"})
            stale = "2026-01-04T00:00:00Z"
            for invalid in (dict(valid, user={"id": 1}), dict(valid, issue_url="wrong"),
                            dict(valid, created_at=stale, updated_at=stale),
                            dict(valid, updated_at=stale)):
                hub.issue_comments[59] = [invalid]
                with self.assertRaisesRegex(release.ReleaseError, "Codex.*tag-install"):
                    self.controller._check_published_hosts(published, {"Codex": "tag-install"})
            failure = dict(valid, id=9511, body=valid["body"].replace("PASS", "FAIL"))
            hub.issue_comments[59] = [valid, failure]
            with self.assertRaisesRegex(release.ReleaseError, "Codex.*tag-install"):
                self.controller._check_published_hosts(published, {"Codex": "tag-install"})
            for field, replacement in (("release_id", 4), ("tag", "v1.2.0"), ("target", "b" * 40),
                                       ("host", "ChatGPT Workspace"), ("check", "discovery")):
                payload = json.loads(failure["body"].split(": ", 1)[1])
                payload[field] = replacement
                unrelated = dict(failure, body="Published host check: " + json.dumps(payload))
                hub.issue_comments[59] = [valid, unrelated]
                self.controller._check_published_hosts(published, {"Codex": "tag-install"})
                edited = dict(unrelated, updated_at="2026-01-07T00:00:00Z")
                hub.issue_comments[59] = [valid, edited]
                with self.subTest(edited=field), self.assertRaisesRegex(
                        release.ReleaseError, "Codex.*tag-install"):
                    self.controller._check_published_hosts(published, {"Codex": "tag-install"})
            for prefix in (" ", "- ", "\n", "__", "Details follow.\n"):
                moved = dict(failure, id=9515, updated_at="2026-01-07T00:00:00Z",
                             body=prefix + failure["body"])
                hub.issue_comments[59] = [valid, moved]
                with self.subTest(prefix=prefix), self.assertRaisesRegex(
                        release.ReleaseError, "Codex.*tag-install"):
                    self.controller._check_published_hosts(published, {"Codex": "tag-install"})
            for body in ("Updated note", "", failure["body"].split(": ", 1)[1]):
                erased = dict(failure, body=body, updated_at="2026-01-07T00:00:00Z")
                hub.issue_comments[59] = [valid, erased]
                with self.subTest(body=body), self.assertRaisesRegex(
                        release.ReleaseError, "Codex.*tag-install"):
                    self.controller._check_published_hosts(published, {"Codex": "tag-install"})
            for other in (dict(erased, user={"id": 1}), dict(erased, issue_url="other"),
                          dict(valid, body="Ordinary note.")):
                hub.issue_comments[59] = [valid, other]
                self.controller._check_published_hosts(published, {"Codex": "tag-install"})
            erased = dict(erased, body="Updated note")
            hub.issue_comments[59] = [valid, erased]
            hub.start(45, "publish")
            with self.assertRaisesRegex(release.ReleaseError, "Codex.*tag-install"):
                self.controller.prepare("1.1.0", merged, "publish")
            self.assertEqual(self.canonical_catalog_tag(), "v1.0.0")
            publish.assert_called_once_with(2)
            fresh = dict(valid, id=9517, created_at="2026-01-08T00:00:00Z",
                         updated_at="2026-01-08T00:00:00Z")
            both = {"Codex": "tag-install", "ChatGPT Workspace": "tag-install"}
            workspace = dict(valid, id=9513, body=valid["body"].replace("Codex", "ChatGPT Workspace"))
            hub.issue_comments[59] = [valid, workspace, erased, fresh]
            with self.assertRaisesRegex(release.ReleaseError, "ChatGPT Workspace.*tag-install"):
                self.controller._check_published_hosts(published, both)
            hub.issue_comments[59].append(dict(fresh, id=9516, body=workspace["body"]))
            self.controller._check_published_hosts(published, both)
            hub.start(46, "publish")
            self.controller.prepare("1.1.0", merged, "publish")
            publish.assert_called_once_with(2)
            self.assertEqual(self.canonical_catalog_tag(), "v1.1.0")

    def test_release_relay_waits_for_published_host_evidence(self):
        merged = self.require_published_check()
        hub = self.hub
        hub.start(44, "draft")
        self.controller.prepare("1.1.0", merged, "draft")
        hub.publish_fixture(2)
        hub.start(47, "", "workflow_run")
        hub.native["actions/runs/46"] = {
            "id": 46, "event": "release", "conclusion": "success", "run_attempt": 1,
            "path": ".github/workflows/release-event-relay.yml", "actor": hub.owner,
            "triggering_actor": hub.owner, "head_branch": "v1.1.0",
            "head_sha": hub.releases[2]["target_commitish"],
            "display_title": "release-id=2 tag=v1.1.0", "head_repository": {"full_name": hub.repository},
        }
        event = self.root / "event.json"
        event.write_text(json.dumps({"workflow_run": {"id": 46}}))
        os.environ["GITHUB_EVENT_PATH"] = str(event)
        with self.assertRaisesRegex(release.ReleaseError, "Codex.*tag-install"):
            self.controller.handle_release_event("46")
        self.assertEqual(self.canonical_catalog_tag(), "v1.0.0")
        hub.issue_comments[59] = [self.published_pass()]
        self.assertEqual(self.controller.handle_release_event("46")["promotion"], "PASS")

    def test_failed_catalog_gate_needs_new_evidence_and_fresh_ci(self):
        self.exercise_catalog_recovery()

    def test_lost_close_response_cannot_reset_catalog_retry(self):
        self.exercise_catalog_recovery("close")

    def test_interruption_before_catalog_creation_requires_reconciliation(self):
        self.exercise_catalog_recovery("create")

    def test_failed_catalog_replacement_cannot_spawn_another_attempt(self):
        self.exercise_catalog_recovery("replacement")

    def exercise_catalog_recovery(self, interrupt=None):
        merged = self.require_published_check()
        hub = self.hub
        hub.start(44, "publish")
        publish, catalog_ci = hub.publish, hub.catalog_ci
        failure = []

        def publish_once(number):
            result = publish(number)
            hub.issue_comments[59] = [self.published_pass()]
            return result

        def fail_guard(base, integration):
            if not hub.prs[len(hub.prs)]["title"].startswith("chore(catalog)"):
                return catalog_ci(base, integration)
            valid = self.published_pass()
            failed = dict(valid, id=9511, body=valid["body"].replace("PASS", "FAIL"))
            hub.issue_comments[59] = [valid, failed]
            for attempt in range(2):
                if attempt:
                    hub.issue_comments[59] = [valid, dict(failed, body="Note", updated_at="2026-01-07T00:00:00Z")]
                with patch.object(Path, "cwd", return_value=self.root), patch.object(
                        release, "ReleaseController", return_value=self.controller
                ), patch("sys.stderr", new_callable=io.StringIO) as stderr:
                    self.assertEqual(release.main([
                        "validate-catalog-promotion", "--base-sha", base, "--integration-sha", integration,
                    ]), 1)
                lines = stderr.getvalue().splitlines()
                self.assertEqual(len(lines), 1)
                self.assertRegex(lines[0], r"^::error::Published .*Promotion requires Codex tag-install$")
                failure.append(lines[0].removeprefix("::error::"))
            self.assertEqual(failure[0], failure[1])

        wait = hub.wait_for_required_checks

        def watch(number, required):
            if hub.prs[number]["title"].startswith("chore(catalog)"):
                raise release.ReleaseError("Required catalog check failed")
            return wait(number, required)

        with patch.object(hub, "publish", side_effect=publish_once) as publishing:
            with patch.object(hub, "catalog_ci", side_effect=fail_guard), \
                    patch.object(hub, "wait_for_required_checks", side_effect=watch):
                with self.assertRaisesRegex(release.ReleaseError, "Required catalog check failed"):
                    self.controller.prepare("1.1.0", merged, "publish")
            number = len(hub.prs)
            pr = hub.prs[number]
            old_head = pr["head"]["sha"]
            job_id = 200 + number
            run = hub.native[f"actions/runs/{100 + number}"]
            job = hub.native[f"actions/jobs/{job_id}"]
            check = hub.native[f"check-runs/{job_id}"]
            for item in (run, job, check):
                item["conclusion"] = "failure"
            run["name"] = "CI"
            check.update(output={"annotations_count": 1},
                         pull_requests=[{"number": number, "head": pr["head"], "base": pr["base"]}])
            job["completed_at"] = "2026-01-07T01:00:00Z"
            guard = next(s for s in job["steps"] if s["name"].startswith("Enforce forward-only"))
            guard["conclusion"] = "failure"
            hub.checks[number][0].update(state="FAILURE", bucket="fail")
            annotations = [{"annotation_level": "failure", "message": failure[0]}]
            api = hub.api

            def annotated_api(path, **kwargs):
                if path.split("?")[0].endswith(f"/check-runs/{job_id}/annotations"):
                    return annotations
                return api(path, **kwargs)

            hub.start(45, "publish")
            with self.assertRaisesRegex(release.ReleaseError, "Promotion requires Codex"):
                self.controller.prepare("1.1.0", merged, "publish")
            fresh = dict(self.published_pass(), id=9512, created_at="2026-01-08T00:00:00Z",
                         updated_at="2026-01-08T00:00:00Z")
            hub.issue_comments[59].append(fresh)
            publication = dict(hub.releases[2], resolved_target_sha=hub.resolve_tag("v1.1.0"),
                               preparation_record=release.parse_release_record(hub.releases[2]["body"]))
            with patch.object(hub, "api", side_effect=annotated_api):
                for row, change in ((annotations[0], {"message": "Unrelated failure"}),
                                    (annotations[0], {"message": failure[0].replace("Codex", "Other")}),
                                    (check, {"output": {"annotations_count": 2}}),
                                    (check, {"pull_requests": []}),
                                    (check, {"pull_requests": [dict(check["pull_requests"][0], head={"sha": "a" * 40})]}),
                                    (check, {"pull_requests": [dict(check["pull_requests"][0], base={"sha": "b" * 40})]}),
                                    (check, {"app": {"slug": "other"}}),
                                    (pr["head"], {"ref": pr["head"]["ref"] + "-refresh-1"}),
                                    (job, {"steps": job["steps"] + [guard]}),
                                    (job, {"run_attempt": 2}), (run, {"path": "other.yml"}),
                                    (guard, {"conclusion": "success"}),
                                    (job, {"completed_at": fresh["created_at"]})):
                    with self.subTest(change=change), patch.dict(row, change):
                        self.assertFalse(self.controller._host_failure_resolved(
                            publication, pr, pr["base"]["sha"], old_head, [release.CI_CONTEXT],
                        ))
                    self.assertEqual(pr["state"], "open")
                    self.assertEqual(len(hub.prs), number)
                    self.assertEqual(self.canonical_catalog_tag(), "v1.0.0")
                with patch.dict(annotations[0], message="Unrelated failure"):
                    with self.assertRaisesRegex(release.ReleaseError, "Required CI"):
                        self.controller.prepare("1.1.0", merged, "publish")
                self.assertEqual(pr["state"], "open")
                self.assertEqual(len(hub.prs), number)
                if interrupt == "replacement":
                    def fail_successor(pr_number, required):
                        if pr_number == number + 1:
                            raise release.ReleaseError("Replacement CI failed")
                        return wait(pr_number, required)

                    with patch.object(hub, "wait_for_required_checks", side_effect=fail_successor):
                        for dispatch in (46, 47):
                            hub.start(dispatch, "publish")
                            with self.assertRaisesRegex(release.ReleaseError, "Replacement CI failed"):
                                self.controller.prepare("1.1.0", merged, "publish")
                            self.assertEqual(len(hub.prs), number + 1)
                            self.assertEqual(hub.prs[number + 1]["state"], "open")
                    self.assertEqual(self.canonical_catalog_tag(), "v1.0.0")
                    publishing.assert_called_once_with(2)
                    return
                if interrupt:
                    def stop(*args):
                        if interrupt == "close":
                            close(*args)
                        raise release.ReleaseError("Interrupted dispatch")

                    close = hub.close_pull_request
                    operation = "close_pull_request" if interrupt == "close" else "create_pull_request"
                    with patch.object(hub, operation, side_effect=stop):
                        with self.assertRaisesRegex(release.ReleaseError, "Interrupted dispatch"):
                            self.controller.prepare("1.1.0", merged, "publish")
                    self.assertEqual(pr["state"], "closed")
                    hub.start(46, "publish")
                    with self.assertRaisesRegex(release.ReleaseError, "requires reconciliation"):
                        self.controller.prepare("1.1.0", merged, "publish")
                    self.assertEqual(len(hub.prs), number)
                    self.assertEqual(self.canonical_catalog_tag(), "v1.0.0")
                    publishing.assert_called_once_with(2)
                    return
                self.controller.prepare("1.1.0", merged, "publish")
            publishing.assert_called_once_with(2)
        self.assertEqual(pr["state"], "closed")
        self.assertFalse(pr.get("merged_at"))
        replacement = hub.prs[number + 1]
        self.assertTrue(replacement["merged_at"])
        self.assertNotEqual(replacement["head"]["sha"], old_head)
        self.assertEqual(hub.git.tree(old_head), hub.git.tree(replacement["head"]["sha"]))
        self.assertEqual(self.canonical_catalog_tag(), "v1.1.0")

    def test_catalog_read_failures_report_unknown_and_preserve_each_error(self):
        controller = self.controller
        published = {"id": 2}
        for response, reason in (
                (release.ReleaseError("API down"), "API down"),
                ({}, "content"),
                ({"content": None}, "Missing catalog contents"),
                ({"content": "!"}, "base64"),
                ({"content": base64.b64encode(b"{")}, "valid JSON"),
                ({"content": base64.b64encode(b"[]")}, "JSON object"),
                ({"content": base64.b64encode(b'{"plugins":[]}')}, "disagrees")):
            for lost in (None, release.ReleaseError("response lost")):
                with self.subTest(reason=reason, lost=lost), \
                        patch.object(controller.github, "api", side_effect=[response]), \
                        patch.object(controller, "_check_promotion",
                                     side_effect=release.ReleaseError("veto remains")), \
                        patch.object(controller, "_summary") as summary:
                    with self.assertRaisesRegex(release.ReleaseError, "unknown.*veto remains"):
                        controller._reconcile_catalog(published, [], 8, error=lost)
                    report = summary.call_args.args[0]
                    self.assertEqual((report["observed_tag"], report["catalog_pr"], report["release_id"]),
                                     ("unknown", 8, 2))
                    self.assertIn(reason, report["reason"])
                    if lost:
                        self.assertIn(str(lost), report["reason"])

    def test_unreadable_catalog_after_returned_merge_retains_veto(self):
        self.check_unreadable_merge(lost=False)

    def test_unreadable_catalog_after_lost_response_retains_veto(self):
        self.check_unreadable_merge(lost=True)

    def check_unreadable_merge(self, *, lost):
        merged, acceptance = self.protocol_two_source()
        hub = self.hub
        hub.start(44, "publish")
        merge, run = hub.merge_pull_request, self.controller.git.run
        committed = []

        def write(number, *args):
            result = merge(number, *args)
            if hub.prs[number]["title"].startswith("chore(catalog)"):
                committed.append(number)
                self.add_post_merge_revocation(merged, acceptance)
                if lost:
                    raise release.ReleaseError("response lost")
            return result

        def unavailable(*args, **kwargs):
            if committed and args[0] == "fetch":
                raise release.ReleaseError("fetch failed")
            return run(*args, **kwargs)

        with patch.object(hub, "merge_pull_request", side_effect=write), \
                patch.object(self.controller.git, "run", side_effect=unavailable), \
                patch.object(self.controller, "_summary") as summary:
            with self.assertRaisesRegex(release.ReleaseError, "unknown.*fetch failed.*Post-merge revocation"):
                self.controller.prepare("1.1.0", merged, "publish")
        self.assertEqual(len(committed), 1)
        report = summary.call_args.args[0]
        self.assertEqual((report["release_id"], report["catalog_pr"], report["observed_tag"]),
                         (2, committed[0], "unknown"))
        if lost:
            self.assertIn("response lost", report["reason"])
        self.assertEqual(self.canonical_catalog_tag(), "v1.1.0")

    def test_host_failure_during_historical_catalog_merge_blocks_distribution(self):
        source = self.require_published_check()
        hub = self.hub
        hub.start(44, "publish")
        publish, merge = hub.publish, hub.merge_pull_request

        def publish_with_pass(number):
            item = publish(number)
            hub.issue_comments[59] = [self.published_pass()]
            return item

        def late_failure(number, *args):
            if hub.prs[number]["title"].startswith("chore(catalog)"):
                passed = self.published_pass()
                hub.issue_comments[59].append(dict(
                    passed, id=9511, body=passed["body"].replace("PASS", "FAIL")))
            return merge(number, *args)

        with patch.object(hub, "publish", side_effect=publish_with_pass), patch.object(
                hub, "merge_pull_request", side_effect=late_failure):
            with self.assertRaisesRegex(release.ReleaseError, "observed selection v1.1.0.*Promotion requires"):
                self.controller.prepare("1.1.0", source, "publish")
        self.assertEqual(self.canonical_catalog_tag(), "v1.1.0")
        self.assertTrue(hub.releases[2]["immutable"])

    def test_pending_discovery_cannot_override_failed_automation(self):
        merged, _ = self.pending_source()
        self.hub.start(44, "publish")
        self.hub.native["actions/jobs/203"]["conclusion"] = "failure"
        with self.assertRaisesRegex(release.ReleaseError, "CI|job"):
            self.controller.prepare("1.1.0", merged, "publish")
        self.assertNotIn(2, self.hub.releases)
        self.assertEqual(self.canonical_catalog_tag(), "v1.0.0")

    def test_pending_hold_inside_catalog_merge_reports_committed_selection(self):
        source, _ = self.pending_source()
        self.hub.start(44, "publish")
        merge = self.hub.merge_pull_request

        def hold(number, *args):
            if self.hub.prs[number]["title"].startswith("chore(catalog)"):
                os.environ["RELEASE_COMPATIBILITY_HOLD"] = "stop"
            return merge(number, *args)

        with patch.object(self.hub, "merge_pull_request", side_effect=hold):
            with self.assertRaisesRegex(release.ReleaseError, "observed selection v1.1.0.*Outstanding host"):
                self.controller.prepare("1.1.0", source, "publish")
        self.assertEqual(self.canonical_catalog_tag(), "v1.1.0")

    def test_revocation_inside_catalog_merge_reports_committed_selection(self):
        merged, acceptance = self.protocol_two_source()
        self.hub.start(44, "publish")
        merge = self.hub.merge_pull_request

        def race(number, *args):
            if self.hub.prs[number]["title"].startswith("chore(catalog)"):
                self.add_post_merge_revocation(merged, acceptance)
            return merge(number, *args)

        with patch.object(self.hub, "merge_pull_request", side_effect=race):
            with self.assertRaisesRegex(release.ReleaseError, "v1.1.0.*Post-merge revocation"):
                self.controller.prepare("1.1.0", merged, "publish")
        self.assertEqual(self.canonical_catalog_tag(), "v1.1.0")
        self.assertTrue(self.hub.releases[2]["immutable"])

    def test_lost_catalog_response_reconciles_revocation_without_replay(self):
        merged, acceptance = self.protocol_two_source()
        self.hub.start(44, "publish")
        merge = self.hub.merge_pull_request
        attempts = []

        def lose_response(number, *args):
            result = merge(number, *args)
            if self.hub.prs[number]["title"].startswith("chore(catalog)"):
                attempts.append(number)
                self.add_post_merge_revocation(merged, acceptance)
                raise release.ReleaseError("response lost")
            return result

        with patch.object(self.hub, "merge_pull_request", side_effect=lose_response):
            with self.assertRaisesRegex(release.ReleaseError, "v1.1.0.*Post-merge revocation"):
                self.controller.prepare("1.1.0", merged, "publish")
        self.assertEqual(len(attempts), 1)
        self.assertEqual(self.canonical_catalog_tag(), "v1.1.0")

    def test_post_merge_revocation_after_publication_blocks_catalog_promotion(self):
        merged, acceptance = self.protocol_two_source()
        self.hub.start(44, "publish")
        publish = self.hub.publish
        revoked = []

        def publish_then_revoke(release_id):
            published = publish(release_id)
            if not revoked:
                revoked.append(self.add_post_merge_revocation(merged, acceptance))
            return published

        with patch.object(self.hub, "publish", side_effect=publish_then_revoke):
            with self.assertRaisesRegex(release.ReleaseError, "Post-merge revocation"):
                self.controller.prepare("1.1.0", merged, "publish")
        self.assertFalse(self.hub.releases[2]["draft"])
        self.assertEqual(len(revoked), 1)
        self.assertEqual([pr for pr in self.hub.prs.values()
                          if pr.get("title") == "chore(catalog): promote v1.1.0"], [])
        self.assertEqual(self.canonical_catalog_tag(), "v1.0.0")

    def test_post_merge_revocation_blocks_existing_open_catalog_pr_merge(self):
        merged, acceptance = self.protocol_two_source()
        self.hub.start(44, "publish")
        wait = self.hub.wait_for_required_checks
        revoked = []

        def wait_then_revoke(number, required):
            result = wait(number, required)
            pr = self.hub.prs[number]
            if (not revoked
                    and pr.get("title") == "chore(catalog): promote v1.1.0"):
                revoked.append(self.add_post_merge_revocation(merged, acceptance))
            return result

        with patch.object(self.hub, "wait_for_required_checks",
                          side_effect=wait_then_revoke):
            with self.assertRaisesRegex(release.ReleaseError, "Post-merge revocation"):
                self.controller.prepare("1.1.0", merged, "publish")
        self.assertFalse(self.hub.releases[2]["draft"])
        self.assertEqual(len(revoked), 1)
        catalog_prs = [pr for pr in self.hub.prs.values()
                       if pr.get("title") == "chore(catalog): promote v1.1.0"]
        self.assertEqual(len(catalog_prs), 1)
        self.assertEqual(catalog_prs[0]["state"], "open")
        self.assertFalse(catalog_prs[0].get("merged_at"))
        self.assertEqual(self.canonical_catalog_tag(), "v1.0.0")


class AcceptanceLifecycleTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        env = patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        self.fixture = GitFixture(directory.name)
        self.git = self.fixture.git
        self.base = self.fixture.main
        tree = self.git.write_tree(self.base, {"feature.txt": b"reviewed\n"})
        self.head = self.git.commit_tree(tree, [self.base], "Reviewed head")
        self.tree = self.git.tree(self.head)
        self.merged = self.git.commit_tree(
            self.tree, [self.base, self.head], "Owner-approved integration",
        )
        self.merged_at = "2026-01-02T00:00:00Z"
        self.pr = {
            "number": 1,
            "merge_commit_sha": self.merged,
            "merged_at": self.merged_at,
            "merged_by": {"id": release.OWNER_ID},
            "base": {"ref": "main", "sha": self.base},
            "head": {"sha": self.head},
        }

    def acceptance(self, **changes) -> dict:
        evidence = {
            "acceptance_protocol": 2,
            "verdict": "READY",
            "base": self.base,
            "head": self.head,
            "tree": self.tree,
            "independent_review": "accepted",
            "orchestrator_inspection": "accepted",
            "required_ci": "passed",
            "checks": [{"name": release.CI_CONTEXT}],
            "mandatory_feedback": "resolved",
            "compatibility": "reuse",
            "compatibility_reference": self.base,
            "compatibility_reference_evidence": "historical:BASELINE",
            "compatibility_baseline": self.base,
            "compatibility_baseline_evidence": "historical:BASELINE",
            "affected_hosts": [],
            "inventory": release.CURRENT_INVENTORY,
            "threat_model_blob": self.git.blob_sha(
                self.head, "docs/THREAT_MODEL.md"
            ),
            "supersedes": [],
            "resolves": [],
        }
        evidence.update(changes)
        return evidence

    def comment(self, comment_id: int, kind: str, evidence: dict,
                created_at: str, updated_at: str | None = None) -> dict:
        prefixes = {
            "acceptance": "Accepted integration: ",
            "hold": "Integration hold: ",
            "revocation": "Acceptance revocation: ",
            "hold_release": "Integration hold release: ",
        }
        body = prefixes[kind] + json.dumps(
            evidence, sort_keys=True, separators=(",", ":"),
        )
        return {
            "id": comment_id,
            "user": {"id": release.OWNER_ID},
            "issue_url": "https://api.github.com/repos/owner/repo/issues/1",
            "created_at": created_at,
            "updated_at": updated_at or created_at,
            "body": body,
        }

    def bind_merge_evidence(self, lines: list[str]) -> None:
        message = "Owner-approved integration\n\n" + "\n".join(lines)
        self.merged = self.git.commit_tree(
            self.tree, [self.base, self.head], message,
        )
        self.pr["merge_commit_sha"] = self.merged

    def verify_v2(self, comments: list[dict], api=None) -> dict:
        return release._accepted_review_v2(
            self.git, api or Mock(), self.pr, self.base, self.head, self.tree, comments,
        )

    def test_exception_authorization_requires_authenticated_owner_scope(self):
        evidence = self.acceptance(
            verdict="READY WITH EXPLICIT EXCEPTION",
            exception_authorization="issuecomment-9101",
            integration_authorization="issuecomment-9102",
        )
        acceptance = self.comment(
            1070, "acceptance", evidence, "2026-01-01T02:00:00Z",
        )
        def authorization(kind, decision="AUTHORIZED", **changes):
            payload = {
                "base": self.base, "head": self.head, "tree": self.tree,
                "decision": decision,
            }
            payload.update(changes)
            return kind + " authorization: " + json.dumps(
                payload, sort_keys=True, separators=(",", ":"),
            )

        authorizations = {
            9101: {
                "id": 9101, "user": {"id": release.OWNER_ID},
                "issue_url": "https://api.github.com/repos/owner/repo/issues/1",
                "created_at": "2026-01-01T00:00:00Z",
                "updated_at": "2026-01-01T00:00:00Z",
                "body": authorization("Exception"),
            },
            9102: {
                "id": 9102, "user": {"id": release.OWNER_ID},
                "issue_url": "https://api.github.com/repos/owner/repo/issues/1",
                "created_at": "2026-01-01T01:00:00Z",
                "updated_at": "2026-01-01T01:00:00Z",
                "body": authorization("Integration"),
            },
        }

        def api_for(records):
            api = Mock()
            api.repository = "owner/repo"
            api.api = Mock(side_effect=lambda path, **kwargs: records.get(
                int(path.rsplit("/", 1)[1])
            ))
            return api

        self.assertEqual(
            self.verify_v2([acceptance], api_for(authorizations))["acceptance"],
            release._record_identity(acceptance),
        )
        for number, kind in ((9101, "Exception"), (9102, "Integration")):
            valid = authorization(kind)
            decision = authorizations[number]
            with patch.dict(decision, body="Checked the target.\n" + valid + "\nRecorded."):
                self.verify_v2([acceptance], api_for(authorizations))
            for other in ("Exception", "Integration"):
                denial = authorization(other, decision="DENIED")
                for wrapped in ("- " + denial, "> " + denial, denial.replace(" ", "\n", 1)):
                    for lines in ((valid, wrapped), (wrapped, valid)):
                        with self.subTest(number=number, lines=lines), \
                                patch.dict(decision, body="\n".join(lines)), \
                                self.assertRaisesRegex(release.ReleaseError, "one exact structured decision"):
                            self.verify_v2([acceptance], api_for(authorizations))
        combined = dict(authorizations[9101],
                        body=authorization("Exception") + "\n" + authorization("Integration"))
        with self.assertRaisesRegex(release.ReleaseError, "distinct Owner"):
            self.verify_v2([self.comment(
                1070, "acceptance", dict(evidence, integration_authorization="issuecomment-9101"),
                "2026-01-01T02:00:00Z")], api_for({9101: combined}))
        with self.assertRaisesRegex(release.ReleaseError, "one exact structured decision"):
            self.verify_v2([acceptance], api_for({**authorizations, 9101: combined}))
        mutations = (
            ({9102: authorizations[9102]}, "authenticated Owner"),
            ({**authorizations, 9101: {**authorizations[9101], "user": {"id": 1}}},
             "authenticated Owner"),
            ({**authorizations, 9101: {**authorizations[9101],
                                      "updated_at": "2026-01-01T00:30:00Z"}},
             "authenticated Owner"),
            ({**authorizations, 9101: {**authorizations[9101],
                                      "issue_url": "https://api.github.com/repos/owner/repo/issues/2"}},
             "authenticated Owner"),
            ({**authorizations, 9101: {**authorizations[9101],
                                      "body": authorization("Exception", base="0" * 40)}},
             "exact integration"),
            ({**authorizations, 9101: {**authorizations[9101],
                                      "body": authorization("Exception", decision="DENIED")}},
             "exact integration"),
            ({**authorizations, 9101: {**authorizations[9101],
                                      "body": "Exception authorization: not-json"}},
             "malformed"),
            ({**authorizations, 9101: {**authorizations[9101],
                                      "body": "Owner decision without a structured authorization"}},
             "one exact structured decision"),
            ({**authorizations, 9101: {**authorizations[9101],
                                      "body": f"Owner decision base {self.base} head {self.head} tree {self.tree}: exception denied"}},
             "one exact structured decision"),
            ({**authorizations, 9101: {**authorizations[9101],
                                      "body": authorization("Exception") + "\n" + authorization("Exception", decision="DENIED")}},
             "one exact structured decision"),
            ({**authorizations, 9101: {**authorizations[9101],
                                      "created_at": "2026-01-01T03:00:00Z",
                                      "updated_at": "2026-01-01T03:00:00Z"}},
             "precede acceptance"),
        )
        for records, message in mutations:
            with self.subTest(message=message):
                with self.assertRaisesRegex(release.ReleaseError, message):
                    self.verify_v2([acceptance], api_for(records))

    def test_acceptance_requires_unambiguous_premerge_order(self):
        pre = self.comment(
            1001, "acceptance", self.acceptance(), "2026-01-01T00:00:00Z",
        )
        result = self.verify_v2([pre])
        self.assertEqual(result["acceptance"], release._record_identity(pre))

        post = self.comment(
            1002, "acceptance", self.acceptance(), "2026-01-03T00:00:00Z",
        )
        with self.assertRaisesRegex(release.ReleaseError, "pre-merge"):
            self.verify_v2([post])

        edited = self.comment(
            1003, "acceptance", self.acceptance(),
            "2026-01-01T00:00:00Z", "2026-01-01T01:00:00Z",
        )
        with self.assertRaisesRegex(release.ReleaseError, "edited"):
            self.verify_v2([edited])

        feedback = self.comment(
            1004, "acceptance", self.acceptance(mandatory_feedback="open"),
            "2026-01-01T00:00:00Z",
        )
        with self.assertRaisesRegex(release.ReleaseError, "final readiness"):
            self.verify_v2([feedback])

    def test_equal_timestamp_acceptance_requires_merge_bound_identity(self):
        equal = self.comment(
            1010, "acceptance", self.acceptance(), self.merged_at,
        )
        with self.assertRaisesRegex(release.ReleaseError, "Ambiguous"):
            self.verify_v2([equal])

        self.bind_merge_evidence(["Acceptance evidence: issuecomment-9999"])
        with self.assertRaisesRegex(release.ReleaseError, "Ambiguous"):
            self.verify_v2([equal])

        identity = release._record_identity(equal)
        self.bind_merge_evidence([f"Acceptance evidence: {identity}"])
        self.assertEqual(self.verify_v2([equal])["acceptance"], identity)

        api = CommentsAPI("owner/repo", [equal])
        selected = release._accepted_review(
            self.git, api, self.pr, self.base, self.head, self.tree,
        )
        self.assertEqual(selected["acceptance"], identity)
        self.assertEqual(selected["acceptance_protocol"], 2)

    def test_holds_require_existing_applicable_resolution(self):
        hold = self.comment(
            1020, "hold",
            {"base": self.base, "head": self.head, "tree": self.tree},
            "2026-01-01T00:00:00Z",
        )
        acceptance = self.comment(
            1021, "acceptance", self.acceptance(), "2026-01-01T01:00:00Z",
        )
        with self.assertRaisesRegex(release.ReleaseError, "hold unresolved"):
            self.verify_v2([hold, acceptance])

        hold_id = release._record_identity(hold)
        acceptance["body"] = acceptance["body"].replace(
            '"resolves":[]', f'"resolves":["{hold_id}"]',
        )
        self.assertEqual(
            self.verify_v2([hold, acceptance])["acceptance"],
            release._record_identity(acceptance),
        )

        unknown = self.comment(
            1022, "acceptance",
            self.acceptance(resolves=["issuecomment-4242:" + "0" * 64]),
            "2026-01-01T01:00:00Z",
        )
        with self.assertRaisesRegex(release.ReleaseError, "unknown"):
            self.verify_v2([unknown])

        later_hold = self.comment(
            1023, "hold",
            {"base": self.base, "head": self.head, "tree": self.tree},
            "2026-01-01T02:00:00Z",
        )
        later_id = release._record_identity(later_hold)
        late_resolution = self.comment(
            1024, "acceptance", self.acceptance(resolves=[later_id]),
            "2026-01-01T01:00:00Z",
        )
        with self.assertRaisesRegex(release.ReleaseError, "later lifecycle"):
            self.verify_v2([late_resolution, later_hold])

        other_integration = self.comment(
            1025, "hold",
            {"base": "0" * 40, "head": self.head, "tree": self.tree},
            "2026-01-01T00:00:00Z",
        )
        other_id = release._record_identity(other_integration)
        cross_resolution = self.comment(
            1026, "acceptance", self.acceptance(resolves=[other_id]),
            "2026-01-01T01:00:00Z",
        )
        with self.assertRaisesRegex(release.ReleaseError, "another integration"):
            self.verify_v2([cross_resolution, other_integration])

        invalid_hold = self.comment(
            1027, "hold",
            {"base": self.base, "head": self.head, "tree": self.tree,
             "acceptance": 1},
            "2026-01-01T00:00:00Z",
        )
        with self.assertRaisesRegex(release.ReleaseError, "invalid acceptance"):
            self.verify_v2([invalid_hold, acceptance])

    def test_lifecycle_references_require_existing_applicable_records(self):
        acceptance = self.comment(
            1028, "acceptance", self.acceptance(), "2026-01-01T01:00:00Z",
        )
        missing = "issuecomment-4242:" + "0" * 64
        revocation = self.comment(
            1029, "revocation",
            {"base": self.base, "head": self.head, "tree": self.tree,
             "acceptance": missing},
            "2026-01-01T02:00:00Z",
        )
        with self.assertRaisesRegex(release.ReleaseError, "unknown acceptance"):
            self.verify_v2([acceptance, revocation])

        scoped_hold = self.comment(
            1030, "hold",
            {"base": self.base, "head": self.head, "tree": self.tree,
             "acceptance": missing},
            "2026-01-01T00:00:00Z",
        )
        with self.assertRaisesRegex(release.ReleaseError, "unknown acceptance"):
            self.verify_v2([scoped_hold, acceptance])

        unknown_release = self.comment(
            1031, "hold_release",
            {"base": self.base, "head": self.head, "tree": self.tree,
             "hold": missing},
            "2026-01-03T01:00:00Z",
        )
        with self.assertRaisesRegex(release.ReleaseError, "unknown hold"):
            self.verify_v2([acceptance, unknown_release])

    def test_post_merge_holds_require_post_merge_release(self):
        hold = self.comment(
            1030, "hold",
            {"base": self.base, "head": self.head, "tree": self.tree},
            "2026-01-03T00:00:00Z",
        )
        acceptance = self.comment(
            1031, "acceptance", self.acceptance(), "2026-01-01T00:00:00Z",
        )
        with self.assertRaisesRegex(release.ReleaseError, "Post-merge hold"):
            self.verify_v2([hold, acceptance])

        hold_id = release._record_identity(hold)
        early_release = self.comment(
            1032, "hold_release",
            {"base": self.base, "head": self.head, "tree": self.tree,
             "hold": hold_id},
            "2026-01-01T00:00:00Z",
        )
        with self.assertRaisesRegex(release.ReleaseError, "post-merge operation"):
            self.verify_v2([hold, early_release, acceptance])

        release_record = self.comment(
            1033, "hold_release",
            {"base": self.base, "head": self.head, "tree": self.tree,
             "hold": hold_id},
            "2026-01-03T01:00:00Z",
        )
        self.assertEqual(
            self.verify_v2([hold, release_record, acceptance])["acceptance"],
            release._record_identity(acceptance),
        )

    def test_equal_timestamp_hold_uses_lifecycle_binding(self):
        hold = self.comment(
            1040, "hold",
            {"base": self.base, "head": self.head, "tree": self.tree},
            self.merged_at,
        )
        acceptance = self.comment(
            1041, "acceptance",
            self.acceptance(resolves=[release._record_identity(hold)]),
            self.merged_at,
        )
        with self.assertRaisesRegex(release.ReleaseError, "Ambiguous"):
            self.verify_v2([hold, acceptance])

        self.bind_merge_evidence([
            f"Acceptance evidence: {release._record_identity(acceptance)}",
            f"Lifecycle evidence: {release._record_identity(hold)}",
        ])
        self.assertEqual(
            self.verify_v2([hold, acceptance])["acceptance"],
            release._record_identity(acceptance),
        )

    def test_supersession_and_premerge_revocation_leave_one_final_acceptance(self):
        first = self.comment(
            1050, "acceptance", self.acceptance(), "2026-01-01T00:00:00Z",
        )
        second = self.comment(
            1051, "acceptance", self.acceptance(), "2026-01-01T01:00:00Z",
        )
        with self.assertRaisesRegex(release.ReleaseError, "ambiguous final acceptance"):
            self.verify_v2([first, second])

        first_id = release._record_identity(first)
        second["body"] = second["body"].replace(
            '"supersedes":[]', f'"supersedes":["{first_id}"]',
        )
        self.assertEqual(
            self.verify_v2([first, second])["acceptance"],
            release._record_identity(second),
        )

        revocation = self.comment(
            1052, "revocation",
            {"base": self.base, "head": self.head, "tree": self.tree,
             "acceptance": first_id},
            "2026-01-01T00:30:00Z",
        )
        revocation_id = release._record_identity(revocation)
        second["body"] = second["body"].replace(
            '"resolves":[]', f'"resolves":["{revocation_id}"]',
        )
        self.assertEqual(
            self.verify_v2([first, revocation, second])["acceptance"],
            release._record_identity(second),
        )

        final_id = release._record_identity(second)
        final_revocation = self.comment(
            1053, "revocation",
            {"base": self.base, "head": self.head, "tree": self.tree,
             "acceptance": final_id},
            "2026-01-01T01:30:00Z",
        )
        with self.assertRaisesRegex(release.ReleaseError, "final acceptance"):
            self.verify_v2([first, revocation, final_revocation, second])

    def test_post_merge_revocation_blocks_without_erasing_merge_evidence(self):
        acceptance = self.comment(
            1060, "acceptance", self.acceptance(), "2026-01-01T00:00:00Z",
        )
        revocation = self.comment(
            1061, "revocation",
            {"base": self.base, "head": self.head, "tree": self.tree,
             "acceptance": release._record_identity(acceptance)},
            "2026-01-03T00:00:00Z",
        )
        before = (
            self.git.resolve(self.merged),
            self.git.parents(self.merged),
            self.git.tree(self.merged),
        )
        with self.assertRaisesRegex(release.ReleaseError, "Post-merge revocation"):
            self.verify_v2([acceptance, revocation])
        after = (
            self.git.resolve(self.merged),
            self.git.parents(self.merged),
            self.git.tree(self.merged),
        )
        self.assertEqual(after, before)

    def test_ambiguous_hold_target_cannot_disappear_during_filtering(self):
        ready = self.comment(1200, "acceptance", self.acceptance(), "2026-01-01T00:00:00Z")
        target = dict(base=self.base, head=self.head, tree=self.tree)

        def hold(fields):
            return self.comment(1201, "hold", fields, "2026-01-01T01:00:00Z")

        with self.assertRaisesRegex(release.ReleaseError, "hold unresolved"):
            self.verify_v2([ready, hold(target)])
        for field, value in target.items():
            old = {**target, field: "a" * 40}
            self.assertEqual(self.verify_v2([ready, hold(old)])["acceptance"],
                             release._record_identity(ready))
            for created in ("2026-01-01T01:00:00Z", "2026-01-03T00:00:00Z"):
                edited = dict(hold(old), created_at=created, updated_at="2026-01-04T00:00:00Z")
                with self.subTest(field=field, created=created), self.assertRaisesRegex(
                        release.ReleaseError, "edited"):
                    self.verify_v2([ready, edited])
            for first, second in ((value, old[field]), (old[field], value)):
                record = hold(target)
                key = f'"{field}":"{value}"'
                record["body"] = record["body"].replace(
                    key, f'"{field}":"{first}","{field}":"{second}"')
                with self.subTest(field=field, first=first), self.assertRaisesRegex(
                        release.ReleaseError, "duplicate JSON fields"):
                    self.verify_v2([ready, record])
            for fields in ({k: v for k, v in target.items() if k != field},
                           {**target, field: "bad"}, {**target, field: None}):
                with self.subTest(target=fields), self.assertRaisesRegex(
                        release.ReleaseError, "lifecycle target"):
                    self.verify_v2([ready, hold(fields)])

    def test_pending_discovery_is_not_pass_or_a_downgrade(self):
        pending = self.acceptance(compatibility="production-pending", compatibility_reference=self.head,
                                  compatibility_reference_evidence="production-pending",
                                  compatibility_baseline_evidence="production-pending")
        def decision(data):
            return self.comment(917, "acceptance", data, "2026-01-01T00:00:00Z")

        for change in ({"compatibility": "PASS"}, {"compatibility": "reuse"},
                       {"compatibility_reference": self.base}, {"affected_hosts": ["Codex", "Codex"]},
                       {"published_host_checks": {"Codex": "tag-install"}}, {"result": "PASS"},
                       {"compatibility_reference_evidence": "issuecomment-1"}):
            with self.subTest(change=change), self.assertRaises(release.ReleaseError):
                self.verify_v2([decision(dict(pending, **change))])
        prior = decision(self.acceptance())
        veto = self.comment(918, "revocation", {
            "base": self.base, "head": self.head, "tree": self.tree,
            "acceptance": release._record_identity(prior),
        }, "2026-01-01T01:00:00Z")
        fresh = self.comment(919, "acceptance", dict(pending, resolves=[release._record_identity(veto)]),
                             "2026-01-01T02:00:00Z")
        with self.assertRaisesRegex(release.ReleaseError, "downgrade"):
            self.verify_v2([prior, veto, fresh])
        prior = decision(dict(pending, affected_hosts=["Codex"]))
        veto = self.comment(918, "revocation", {
            "base": self.base, "head": self.head, "tree": self.tree,
            "acceptance": release._record_identity(prior),
        }, "2026-01-01T01:00:00Z")
        fresh = self.comment(919, "acceptance", dict(pending, resolves=[release._record_identity(veto)]),
                             "2026-01-01T02:00:00Z")
        with self.assertRaisesRegex(release.ReleaseError, "loses pending"):
            self.verify_v2([prior, veto, fresh])

    def test_edited_lifecycle_diagnostic_precedes_parsing(self):
        for body in ("- Integration hold: {}", "Integration hold: {", "Integration hold: {}"):
            row = self.comment(91882, "hold", {}, "2026-01-01T00:00:00Z", self.merged_at)
            row["body"] = body
            with self.subTest(body=body), self.assertRaisesRegex(release.ReleaseError, "edited.*91882"):
                self.verify_v2([row])
            with self.assertRaises(release.ReleaseError):
                self.verify_v2([dict(row, updated_at=row["created_at"])])

    def test_missing_marker_does_not_resolve_an_edited_hold(self):
        ready = self.comment(1252, "acceptance", self.acceptance(), "2026-01-01T00:00:00Z")
        hold = self.comment(1253, "hold", dict(base=self.base, head=self.head, tree=self.tree),
                            "2026-01-01T01:00:00Z", "2026-01-01T02:00:00Z")
        for body in ("Updated note", "", hold["body"].split(": ", 1)[1]):
            with self.subTest(body=body), self.assertRaisesRegex(release.ReleaseError, "original scope"):
                self.verify_v2([ready, dict(hold, body=body)])

    def test_displaced_markers_and_changed_protocol_cannot_hide_a_decision(self):
        ready = self.comment(1250, "acceptance", self.acceptance(), "2026-01-01T00:00:00Z")
        for prefix in (" ", "- ", "> ", "Note: ", "__"):
            with self.subTest(prefix=prefix), self.assertRaisesRegex(release.ReleaseError, "marker"):
                self.verify_v2([dict(ready, body=prefix + ready["body"])])
        for protocol in ("2", 1, None):
            evidence = self.acceptance(base="a" * 40, acceptance_protocol=protocol)
            if protocol is None:
                del evidence["acceptance_protocol"]
            duplicate = self.comment(1251, "acceptance", evidence, "2026-01-01T01:00:00Z",
                                     "2026-01-01T02:00:00Z")
            with self.subTest(protocol=protocol), self.assertRaisesRegex(release.ReleaseError, "edited"):
                self.verify_v2([ready, duplicate])

    def test_reissuance_requires_unchanged_compatibility_identity(self):
        first = self.comment(1202, "acceptance", self.acceptance(), "2026-01-01T00:00:00Z")
        for field in ("compatibility_reference", "compatibility_baseline",
                      "compatibility_reference_evidence", "compatibility_baseline_evidence"):
            change = {field: "issuecomment-9001" if field.endswith("evidence") else "f" * 40}
            second = self.comment(1203, "acceptance", self.acceptance(
                supersedes=[release._record_identity(first)], **change), "2026-01-01T01:00:00Z")
            with self.subTest(field=field), self.assertRaisesRegex(
                    release.ReleaseError, "compatibility identity"):
                self.verify_v2([first, second])

    def test_fresh_identity_requires_retirement_and_preserves_holds(self):
        first = self.comment(1210, "acceptance", self.acceptance(), "2026-01-01T00:00:00Z")
        target = dict(base=self.base, head=self.head, tree=self.tree)
        hold = self.comment(1211, "hold", target, "2026-01-01T01:00:00Z")
        veto = self.comment(1212, "revocation", dict(target, acceptance=release._record_identity(first)),
                            "2026-01-01T02:00:00Z")
        resolved = [release._record_identity(veto)]
        def fresh():
            return self.comment(1213, "acceptance", self.acceptance(
                compatibility_reference="b" * 40, compatibility_baseline="b" * 40,
                resolves=resolved), "2026-01-01T03:00:00Z")
        with self.assertRaisesRegex(release.ReleaseError, "hold unresolved"):
            self.verify_v2([first, veto, hold, fresh()])
        resolved.append(release._record_identity(hold))
        self.assertEqual(self.verify_v2([first, veto, hold, fresh()])["acceptance"],
                         release._record_identity(fresh()))

    def test_duplicate_lifecycle_fields_are_rejected(self):
        acceptance = self.comment(
            1100, "acceptance", self.acceptance(), "2026-01-01T00:00:00Z",
        )
        self.assertEqual(
            self.verify_v2([acceptance])["acceptance"],
            release._record_identity(acceptance),
        )
        top_level = self.comment(
            1101, "acceptance", self.acceptance(), "2026-01-01T00:00:00Z",
        )
        top_level["body"] = top_level["body"].replace(
            '"verdict":"READY"', '"verdict":"BLOCKED","verdict":"READY"', 1,
        )
        with self.assertRaisesRegex(release.ReleaseError, "duplicate JSON fields"):
            self.verify_v2([top_level])
        feedback = self.comment(
            1102, "acceptance", self.acceptance(), "2026-01-01T00:00:00Z",
        )
        feedback["body"] = feedback["body"].replace(
            '"mandatory_feedback":"resolved"',
            '"mandatory_feedback":"open","mandatory_feedback":"resolved"', 1,
        )
        with self.assertRaisesRegex(release.ReleaseError, "duplicate JSON fields"):
            self.verify_v2([feedback])
        nested = self.comment(
            1103, "acceptance", self.acceptance(), "2026-01-01T00:00:00Z",
        )
        nested["body"] = nested["body"].replace(
            '"checks":[{"name":"' + release.CI_CONTEXT + '"}]',
            '"checks":[{"name":"other","name":"' + release.CI_CONTEXT + '"}]', 1,
        )
        with self.assertRaisesRegex(release.ReleaseError, "duplicate JSON fields"):
            self.verify_v2([nested])

    def test_unlinked_reissuance_cannot_bypass_supersession_chain(self):
        first = self.comment(
            1110, "acceptance", self.acceptance(), "2026-01-01T00:00:00Z",
        )
        first_id = release._record_identity(first)
        revocation = self.comment(
            1111, "revocation",
            {"base": self.base, "head": self.head, "tree": self.tree,
             "acceptance": first_id},
            "2026-01-01T00:30:00Z",
        )
        revocation_id = release._record_identity(revocation)
        unlinked = self.comment(
            1112, "acceptance",
            self.acceptance(resolves=[revocation_id]),
            "2026-01-01T01:00:00Z",
        )
        with self.assertRaisesRegex(release.ReleaseError, "ambiguous final acceptance"):
            self.verify_v2([first, revocation, unlinked])
        linked = self.comment(
            1113, "acceptance",
            self.acceptance(supersedes=[first_id], resolves=[revocation_id]),
            "2026-01-01T01:00:00Z",
        )
        third = self.comment(
            1114, "acceptance",
            self.acceptance(
                supersedes=[release._record_identity(linked)],
                resolves=[revocation_id],
            ),
            "2026-01-01T02:00:00Z",
        )
        self.assertEqual(
            self.verify_v2([first, revocation, linked, third])["acceptance"],
            release._record_identity(third),
        )
        unrelated = self.comment(
            1115, "acceptance", self.acceptance(), "2026-01-01T02:00:00Z",
        )
        with self.assertRaisesRegex(release.ReleaseError, "ambiguous final acceptance"):
            self.verify_v2([first, revocation, unrelated])

    def test_lifecycle_timestamps_require_exact_parseable_values(self):
        for index, value in enumerate((
            "", "2026-01-01", "2026-02-30T00:00:00Z", "not-a-timestamp",
        )):
            record = self.comment(
                1120 + index, "acceptance", self.acceptance(), value,
            )
            with self.subTest(value=value), self.assertRaisesRegex(
                release.ReleaseError, "timestamp is invalid",
            ):
                self.verify_v2([record])

    def test_equal_timestamp_comments_order_by_comment_identity(self):
        acceptance = self.comment(
            1130, "acceptance", self.acceptance(), "2026-01-01T00:00:00Z",
        )
        acceptance_id = release._record_identity(acceptance)
        revocation = self.comment(
            1131, "revocation",
            {"base": self.base, "head": self.head, "tree": self.tree,
             "acceptance": acceptance_id},
            "2026-01-01T00:00:00Z",
        )
        revocation_id = release._record_identity(revocation)
        final = self.comment(
            1132, "acceptance",
            self.acceptance(supersedes=[acceptance_id], resolves=[revocation_id]),
            "2026-01-01T00:00:00Z",
        )
        self.assertEqual(
            self.verify_v2([acceptance, revocation, final])["acceptance"],
            release._record_identity(final),
        )
        earlier = self.comment(
            1129, "revocation",
            {"base": self.base, "head": self.head, "tree": self.tree,
             "acceptance": acceptance_id},
            "2026-01-01T00:00:00Z",
        )
        with self.assertRaisesRegex(release.ReleaseError, "later lifecycle"):
            self.verify_v2([acceptance, earlier])

    def test_protocol_two_identity_binds_exact_body(self):
        comment = self.comment(
            1140, "acceptance", self.acceptance(), self.merged_at,
        )
        original = release._record_identity(comment)
        comment["body"] += "\n"
        appended = release._record_identity(comment)
        self.assertNotEqual(original, appended)
        self.bind_merge_evidence([f"Acceptance evidence: {original}"])
        with self.assertRaisesRegex(release.ReleaseError, "Ambiguous"):
            self.verify_v2([comment])
        self.bind_merge_evidence([f"Acceptance evidence: {appended}"])
        self.assertEqual(
            self.verify_v2([comment])["acceptance"], appended,
        )

    def test_obsolete_protocol_one_records_do_not_require_protocol_two_fields(self):
        other = {"base": "4" * 40, "head": "5" * 40, "tree": "6" * 40}
        legacy_evidence = {
            "verdict": "READY", **other,
            "independent_review": "accepted",
            "orchestrator_inspection": "accepted",
            "required_ci": "passed",
            "checks": [{"name": release.CI_CONTEXT}],
            "compatibility": "reuse",
        }
        obsolete = self.comment(
            1150, "acceptance", legacy_evidence, "2026-01-01T00:00:00Z",
        )
        edited_obsolete = self.comment(
            1151, "acceptance", legacy_evidence,
            "2026-01-01T00:00:00Z", "2026-01-01T01:00:00Z",
        )
        current = self.comment(
            1152, "acceptance", self.acceptance(), "2026-01-01T01:00:00Z",
        )
        self.assertEqual(
            self.verify_v2([obsolete, current])["acceptance"],
            release._record_identity(current),
        )
        for updated in (edited_obsolete["updated_at"], self.merged_at, "2026-01-03T00:00:00Z"):
            with self.subTest(updated=updated), self.assertRaisesRegex(release.ReleaseError, "edited"):
                self.verify_v2([obsolete, dict(edited_obsolete, updated_at=updated), current])
        obsolete_id = release._record_identity(obsolete)
        cross = self.comment(
            1153, "acceptance",
            self.acceptance(supersedes=[obsolete_id]),
            "2026-01-01T01:30:00Z",
        )
        with self.assertRaisesRegex(release.ReleaseError, "another integration"):
            self.verify_v2([obsolete, cross])
        current_id = release._record_identity(current)
        reverse = self.comment(
            1154, "revocation", {**other, "acceptance": current_id},
            "2026-01-01T01:40:00Z",
        )
        with self.assertRaisesRegex(release.ReleaseError, "another integration"):
            self.verify_v2([current, reverse])

    def test_protocol_one_equal_timestamp_semantics_are_preserved(self):
        process = self.git.show(self.base, "docs/PROCESS.md").decode("utf-8")
        legacy_process = process.replace(
            f"Skill inventory contract: {release.CURRENT_INVENTORY}",
            f"Skill inventory contract: {release.LEGACY_INVENTORY}",
        )
        remove = release.package_paths(release.CURRENT_INVENTORY) - release.package_paths(
            release.LEGACY_INVENTORY
        )
        legacy_base = rewrite_commit(
            self.git, self.base, remove=remove,
            files={"docs/PROCESS.md": legacy_process},
            message="Historical three-Skill base",
        )
        legacy_tree = self.git.write_tree(
            legacy_base, {"feature.txt": b"reviewed\n"},
        )
        legacy_head = self.git.commit_tree(
            legacy_tree, [legacy_base], "Historical reviewed head",
        )
        legacy_merged = self.git.commit_tree(
            legacy_tree, [legacy_base, legacy_head], "Historical integration",
        )
        evidence = {
            "verdict": "READY",
            "base": legacy_base,
            "head": legacy_head,
            "tree": legacy_tree,
            "independent_review": "accepted",
            "orchestrator_inspection": "accepted",
            "required_ci": "passed",
            "checks": [{"name": release.CI_CONTEXT}],
            "compatibility": "reuse",
            "compatibility_reference": legacy_head,
            "compatibility_reference_evidence": "issuecomment-1",
            "compatibility_baseline": legacy_head,
            "compatibility_baseline_evidence": "issuecomment-1",
            "affected_hosts": ["Codex"],
        }
        pr = {**self.pr, "merge_commit_sha": legacy_merged}
        comment = self.comment(1070, "acceptance", evidence, self.merged_at)
        api = CommentsAPI("owner/repo", [comment])
        with patch.dict(os.environ, {"QUALIFIED_FIXTURE_SHA": legacy_base}):
            selected = release._accepted_review(
                self.git, api, pr, legacy_base, legacy_head, legacy_tree,
            )
        self.assertEqual(selected["acceptance_protocol"], 1)
        self.assertEqual(selected["acceptance_created_at"], self.merged_at)
        self.assertEqual(selected["compatibility_reference"], legacy_base)
        self.assertEqual(selected["compatibility_baseline"], legacy_base)
        self.assertEqual(
            selected["compatibility_reference_evidence"], "historical:BASELINE",
        )
        self.assertFalse(selected["historical_acceptance"])
        self.assertEqual(selected["affected_hosts"], ["Codex"])

    def test_lifecycle_blockers_are_scoped_to_the_current_integration(self):
        other = {"base": "4" * 40, "head": "5" * 40, "tree": "6" * 40}
        previous_acceptance = self.comment(
            1080, "acceptance", self.acceptance(**other),
            self.merged_at,
        )
        previous_id = release._record_identity(previous_acceptance)
        previous_revocation = self.comment(
            1081, "revocation", {**other, "acceptance": previous_id},
            "2026-01-03T00:00:00Z",
        )
        previous_hold = self.comment(
            1082, "hold", other, "2025-12-31T00:00:00Z",
        )
        previous_hold_id = release._record_identity(previous_hold)
        current = self.comment(
            1083, "acceptance", self.acceptance(), "2026-01-01T12:00:00Z",
        )
        self.assertEqual(
            self.verify_v2([
                previous_acceptance, previous_revocation, previous_hold, current,
            ])["acceptance"],
            release._record_identity(current),
        )

        cross_acceptance = self.comment(
            1084, "acceptance", self.acceptance(resolves=[previous_hold_id]),
            "2026-01-01T13:00:00Z",
        )
        with self.assertRaisesRegex(release.ReleaseError, "another integration"):
            self.verify_v2([previous_hold, cross_acceptance])

        cross_revocation = self.comment(
            1085, "revocation", {
                "base": self.base, "head": self.head, "tree": self.tree,
                "acceptance": previous_id,
            }, "2026-01-01T14:00:00Z",
        )
        with self.assertRaisesRegex(release.ReleaseError, "another integration"):
            self.verify_v2([previous_acceptance, current, cross_revocation])

        cross_release = self.comment(
            1086, "hold_release", {
                "base": self.base, "head": self.head, "tree": self.tree,
                "hold": previous_hold_id,
            }, "2026-01-03T01:00:00Z",
        )
        with self.assertRaisesRegex(release.ReleaseError, "another integration"):
            self.verify_v2([previous_hold, current, cross_release])

    def test_supersession_history_must_remain_linear(self):
        first = self.comment(
            1090, "acceptance", self.acceptance(), "2026-01-01T00:00:00Z",
        )
        first_id = release._record_identity(first)
        second = self.comment(
            1091, "acceptance", self.acceptance(supersedes=[first_id]),
            "2026-01-01T01:00:00Z",
        )
        branch = self.comment(
            1092, "acceptance", self.acceptance(supersedes=[first_id]),
            "2026-01-01T02:00:00Z",
        )
        with self.assertRaisesRegex(release.ReleaseError, "branched or invalid"):
            self.verify_v2([first, second, branch])

        second_id = release._record_identity(second)
        third = self.comment(
            1093, "acceptance", self.acceptance(supersedes=[second_id]),
            "2026-01-01T03:00:00Z",
        )
        third_id = release._record_identity(third)
        self.assertEqual(
            self.verify_v2([first, second, third])["acceptance"], third_id,
        )

        merged = self.comment(
            1094, "acceptance",
            self.acceptance(supersedes=[second_id, third_id]),
            "2026-01-01T04:00:00Z",
        )
        with self.assertRaisesRegex(release.ReleaseError, "branched or invalid"):
            self.verify_v2([first, second, third, merged])

        duplicate = self.comment(
            1095, "acceptance", self.acceptance(supersedes=[first_id, first_id]),
            "2026-01-01T05:00:00Z",
        )
        with self.assertRaisesRegex(release.ReleaseError, "branched or invalid"):
            self.verify_v2([first, duplicate])

    def test_protocol_selection_follows_immutable_inventory_contract(self):
        self.assertEqual(
            release.declared_inventory(self.git, self.head),
            release.CURRENT_INVENTORY,
        )
        legacy_evidence = {
            "verdict": "READY", "base": self.base, "head": self.head,
            "tree": self.tree, "independent_review": "accepted",
            "orchestrator_inspection": "accepted", "required_ci": "passed",
            "checks": check_rows(), "compatibility": "reuse",
        }
        legacy_comment = self.comment(
            1096, "acceptance", legacy_evidence, "2026-01-01T00:00:00Z",
        )
        with self.assertRaisesRegex(release.ReleaseError,
                                    "Acceptance protocol is missing or unsupported"):
            release._accepted_review(
                self.git, CommentsAPI("owner/repo", [legacy_comment]), self.pr,
                self.base, self.head, self.tree,
            )

        current_comment = self.comment(
            1097, "acceptance", self.acceptance(checks=check_rows()),
            "2026-01-01T00:00:00Z",
        )
        responses = {
            "/repos/owner/repo/issues/1/comments?per_page=100&page=1": [
                current_comment,
            ],
            **ci_evidence_responses("owner/repo", self.head, run=1, job=2),
        }
        api = APIGitHub(responses)
        pr = {**self.pr, "user": {"login": "contributor"}}
        with patch.dict(os.environ, {"RELEASE_APP_SLUG": "fixture"}), \
                patch("native_skill_release._source_pr",
                      return_value=(pr, self.base, self.head)):
            selected = release._verify_source_eligibility(
                self.git, api, self.merged, self.merged, [release.CI_CONTEXT],
            )
        self.assertEqual(
            selected[0]["acceptance"], release._record_identity(current_comment),
        )
        self.assertEqual(selected[0]["acceptance_protocol"], 2)
        self.assertEqual(selected[0]["inventory"], release.CURRENT_INVENTORY)

        def accepted(**changes):
            return {
                "acceptance": "issuecomment-2:abc",
                **self.acceptance(checks=check_rows(), **changes),
            }

        for changes, message in (
            ({"inventory": release.LEGACY_INVENTORY},
             "Accepted inventory does not match the selected source"),
            ({"acceptance_protocol": 1},
             "Accepted integration does not use the required acceptance protocol"),
        ):
            with self.subTest(changes=changes), \
                    patch.dict(os.environ, {"RELEASE_APP_SLUG": "fixture"}), \
                    patch("native_skill_release._source_pr",
                          return_value=(pr, self.base, self.head)), \
                    patch("native_skill_release._accepted_review",
                          return_value=accepted(**changes)):
                with self.assertRaisesRegex(release.ReleaseError, message):
                    release._verify_source_eligibility(
                        self.git, api, self.merged, self.merged,
                        [release.CI_CONTEXT],
                    )


class ReleaseRecordTransitionTests(unittest.TestCase):
    def test_available_job_cannot_contradict_required_suite_results(self):
        import yaml

        workflow = yaml.safe_load((ROOT / ".github/workflows/ci.yml").read_text())
        steps = workflow["jobs"]["committed-pr-diff"]["steps"]
        required = tuple(step["name"] for step in steps
                         if step.get("name", "").startswith(("Run ", "Enforce forward-only")))
        self.assertEqual(required, release.RELEASE_CI_STEPS)
        head = "a" * 40
        responses = ci_evidence_responses("owner/repo", head, run=71, job=72, candidate=True)
        job = responses["/repos/owner/repo/actions/jobs/72"]

        for retained in (False, True):
            def verify():
                release._ci_evidence(APIGitHub(responses), check_rows(71, 72), [release.CI_CONTEXT],
                                     head, retained=retained, candidate=True)

            verify()
            original = job["steps"]
            for step in original:
                for variant in ([s for s in original if s != step], original + [step],
                                [dict(s, conclusion="skipped") if s == step else s for s in original]):
                    with self.subTest(step=step["name"], retained=retained), patch.dict(job, steps=variant), \
                            self.assertRaisesRegex(release.ReleaseError, "validation step did not pass"):
                        verify()

    def test_v1_v2_markers_are_strict_and_backward_compatible(self):
        v1 = record_body("v1")
        v2 = record_body("v2")
        with patch.dict(os.environ, {"RELEASE_APP_ID": "19"}):
            v1_version, v1_record = release.parse_versioned_release_record(v1)
            v2_version, v2_record = release.parse_versioned_release_record(v2)
        self.assertEqual((v1_version, v2_version), ("v1", "v2"))
        self.assertEqual(release.release_record_version(v1), "v1")
        self.assertEqual(release.release_record_version(v2), "v2")
        self.assertEqual(set(v2_record) - set(v1_record), V2_ONLY_FIELDS)
        for field in set(v1_record):
            self.assertEqual(v1_record[field], v2_record[field], field)

        for body in (v1, v2):
            self.assertEqual(
                release.release_record_preamble("generated notes\n\n" + body),
                "generated notes\n\n",
            )
            self.assertTrue(release.contains_record_marker(body))
            with self.assertRaises(release.ReleaseError):
                release.require_record_free_notes(body)
        self.assertFalse(release.contains_record_marker("ordinary release notes"))
        self.assertIsNone(release.release_record_version("ordinary release notes"))
        release.require_record_free_notes("ordinary release notes")

        start_v1, end_v1 = release.RECORD_MARKERS["v1"]
        start_v2, end_v2 = release.RECORD_MARKERS["v2"]
        invalid = {
            "both versions": v1 + "\n" + v2,
            "duplicate": v1.replace(end_v1, end_v1 + "\n" + end_v1),
            "unsupported": (
                "<!-- native-skill-release-record-v3\nvalue=1\n"
                "native-skill-release-record-v3 -->"
            ),
            "mixed markers": start_v1 + "\nvalue=1\n" + end_v2,
            "incomplete": start_v1 + "\nvalue=1\n",
            "out of order": end_v1 + "\n" + start_v1,
        }
        for label, body in invalid.items():
            with self.subTest(label=label):
                with self.assertRaises(release.ReleaseError):
                    release.release_record_version(body)
                with self.assertRaises(release.ReleaseError):
                    release.parse_release_record(body)
                with self.assertRaises(release.ReleaseError):
                    release.require_record_free_notes(body)

    def test_generated_release_notes_cannot_contain_any_record_marker(self):
        for body in (record_body("v1"), record_body("v2"),
                     "<!-- native-skill-release-record-v3\nvalue=1\n"
                     "native-skill-release-record-v3 -->"):
            github = release.GitHub("owner/repo")
            before_create = Mock()
            with patch.object(
                    github, "api",
                    return_value={"name": "release", "body": body}):
                with self.assertRaisesRegex(release.ReleaseError, "marker"):
                    github.generate_draft(
                        "v1.2.0", "c" * 40, None, record_body("v2"), before_create,
                    )
            before_create.assert_not_called()

    def test_preparation_marker_selects_candidate_validation_not_catalog_promotion(self):
        base = "1" * 40
        bridge = "2" * 40
        source_base = "0" * 40
        source_head = "5" * 40
        misleading = 'Catalog qualification: {"misleading":"promotion marker"}\n\n'
        substantive = {
            "number": 82,
            "user": {"login": "contributor"},
            "merged_by": {"id": release.OWNER_ID},
            "body": "Reviewed substantive source integration",
        }
        acceptance = {
            "acceptance": "issuecomment-2:abc",
            "checks": check_rows(13, 4),
            "compatibility": "reuse",
            "compatibility_reference": base,
            "compatibility_reference_evidence": "historical:BASELINE",
            "compatibility_baseline": base,
            "compatibility_baseline_evidence": "historical:BASELINE",
            "affected_hosts": [],
            "inventory": release.LEGACY_INVENTORY,
            "threat_model_blob": None,
            "acceptance_protocol": 1,
            "acceptance_created_at": "2026-01-01T00:00:00Z",
        }

        def exercise(version, body, record, *, candidate_step=True,
                     expected=None):
            pr = {
                "number": 83,
                "user": {"login": "fixture[bot]"},
                "merged_by": {"id": 41898282},
                "body": body,
            }
            operation_run = record["operation_run_id"]
            preparation_check = int(record["preparation_check_run"])
            responses = {
                f"/repos/owner/repo/check-runs/{preparation_check}": {
                    "id": preparation_check, "name": release.CHECK_NAME,
                    "head_sha": record["candidate_sha"], "app": {"id": 19},
                    "status": "completed", "conclusion": "success",
                    "details_url": release._run_url("owner/repo", operation_run),
                    "external_id": (
                        f"release-preparation:{operation_run}:"
                        f"{record['version']}:{record['bridge_sha']}"
                    ),
                },
                f"/repos/owner/repo/actions/runs/{operation_run}": {
                    "id": int(operation_run), "run_attempt": 1,
                    "actor": {"id": release.OWNER_ID},
                    "triggering_actor": {"id": release.OWNER_ID},
                    "event": "workflow_dispatch", "head_branch": "main",
                    "path": ".github/workflows/native-skill-release-controller.yml",
                    "head_sha": record["operation_workflow_sha"],
                    "status": "completed", "conclusion": "success",
                },
                **ci_evidence_responses(
                    "owner/repo", bridge, run=11, job=2,
                    candidate=True, candidate_step=candidate_step,
                ),
                **ci_evidence_responses(
                    "owner/repo", source_head, run=13, job=4,
                ),
            }
            git = Mock()
            git.first_parent_contains.return_value = True
            git.run.return_value = release._seal(body)
            git.tree.return_value = "9" * 40
            with patch.dict(os.environ, {
                        "RELEASE_APP_SLUG": "fixture", "RELEASE_APP_ID": "19"}), \
                    patch("native_skill_release.declared_inventory",
                          return_value=release.LEGACY_INVENTORY), \
                    patch("native_skill_release.validate_inventory"), \
                    patch("native_skill_release._source_pr",
                          side_effect=[
                              (pr, base, bridge),
                              (substantive, source_base, source_head),
                          ]), \
                    patch("native_skill_release.validate_prepared_lineage"), \
                    patch("native_skill_release._accepted_review",
                          return_value=acceptance), \
                    patch("native_skill_release.catalog_with_release") as catalog:
                if expected:
                    with self.assertRaisesRegex(release.ReleaseError, expected):
                        release._verify_source_eligibility(
                            git, APIGitHub(responses), "a" * 40, "a" * 40,
                            [release.CI_CONTEXT],
                        )
                else:
                    source, checks = release._verify_source_eligibility(
                        git, APIGitHub(responses), "a" * 40, "a" * 40,
                        [release.CI_CONTEXT],
                    )
                    self.assertEqual(source["acceptance"], "issuecomment-2:abc")
                    self.assertEqual(source["inventory"], release.LEGACY_INVENTORY)
                    self.assertEqual(source["acceptance_protocol"], 1)
                    self.assertEqual(checks, check_rows(11, 2))
                catalog.assert_not_called()

        records = {}
        for version in ("v1", "v2"):
            body = record_body(
                version, bridge=bridge, base=base,
                operation_run_id=10, source_run=11,
            )
            with patch.dict(os.environ, {"RELEASE_APP_ID": "19"}):
                records[version] = release.parse_release_record(body)
            with self.subTest(version=version, case="candidate-validated"):
                exercise(version, misleading + body, records[version])
            with self.subTest(version=version, case="missing-candidate-step"):
                exercise(
                    version, misleading + body, records[version],
                    candidate_step=False,
                    expected="Required integration or candidate validation step did not pass",
                )

        v2 = record_body(
            "v2", bridge=bridge, base=base,
            operation_run_id=10, source_run=11,
        )
        start_v2, end_v2 = release.RECORD_MARKERS["v2"]
        start_v1, end_v1 = release.RECORD_MARKERS["v1"]
        malformed = {
            "mixed-version": v2.replace(end_v2, end_v1),
            "duplicate-end": v2.replace(end_v2, end_v2 + "\n" + end_v2),
            "duplicate-start": v2.replace(start_v2, start_v2 + "\n" + start_v2),
            "unsupported": v2.replace(start_v2, start_v2.replace("-v2", "-v3"))
                             .replace(end_v2, end_v2.replace("-v2", "-v3")),
            "decorated": v2.replace(start_v2, start_v2 + " extra"),
            "untagged-mixed": v2.replace(start_v2, start_v1),
            "missing-end": v2.replace(end_v2, ""),
        }
        for name, body in malformed.items():
            with self.subTest(case=name):
                exercise(
                    "v2", misleading + body, records["v2"],
                    expected="preparation record markers",
                )

    def test_mixed_three_skill_source_uses_five_skill_base_bridge(self):
        with tempfile.TemporaryDirectory() as directory:
            fixture = GitFixture(directory)
            process = fixture.git.show(fixture.main, "docs/PROCESS.md").decode()
            legacy_process = process.replace(
                "Skill inventory contract: five-v2",
                "Skill inventory contract: three-v1",
            )
            remove = release.package_paths(release.CURRENT_INVENTORY) - release.package_paths(
                release.LEGACY_INVENTORY
            )
            source = rewrite_commit(
                fixture.git, fixture.main, remove=remove,
                files={"docs/PROCESS.md": legacy_process},
                message="Older eligible three-Skill source",
            )
            files = {
                path: fixture.git.show(fixture.main, path)
                for path in release.package_paths(release.CURRENT_INVENTORY)
            }
            files["docs/PROCESS.md"] = fixture.git.show(
                fixture.main, "docs/PROCESS.md",
            )
            base = rewrite_commit(
                fixture.git, source, files=files,
                message="Newer five-Skill protected base",
            )
            prepared = release.prepare_revisions(
                fixture.git, source, base, "1.1.0", REPOSITORY,
                release.LEGACY_INVENTORY, release.CURRENT_INVENTORY,
            )
            self.assertEqual(prepared.source_inventory, release.LEGACY_INVENTORY)
            self.assertEqual(prepared.base_inventory, release.CURRENT_INVENTORY)
            self.assertEqual(
                fixture.git.run(
                    "diff", "--name-only", source, prepared.candidate_sha,
                ).splitlines(),
                sorted(release.metadata_paths(release.LEGACY_INVENTORY)),
            )
            self.assertEqual(
                fixture.git.run(
                    "diff", "--name-only", base, prepared.bridge_sha,
                ).splitlines(),
                [],
            )
            self.assertEqual(fixture.git.tree(prepared.bridge_sha), fixture.git.tree(base))
            release.validate_inventory(
                fixture.git, prepared.candidate_sha, release.LEGACY_INVENTORY,
            )
            release.validate_inventory(
                fixture.git, prepared.bridge_sha, release.CURRENT_INVENTORY,
            )

            checks = check_rows()
            run = {
                "id": 1, "run_attempt": 1,
                "actor": {"id": release.OWNER_ID},
                "triggering_actor": {"id": release.OWNER_ID},
                "event": "workflow_dispatch", "head_branch": "main",
                "path": ".github/workflows/native-skill-release-controller.yml",
                "head_sha": source,
            }
            with patch.dict(os.environ, {
                    "OPERATION": "publish", "RELEASE_APP_ID": "19"}):
                body = release.release_record_body(
                    prepared, release.Version.parse("1.1.0"), 83, 99,
                    prepared.previous_tag, release.COMPATIBILITY_DISPOSITION, 82,
                    [checks[0]["link"]], checks, checks, [release.CI_CONTEXT],
                    run, "issuecomment-1:abc",
                )
            with patch.dict(os.environ, {"RELEASE_APP_ID": "19"}):
                record = release.parse_release_record(body)
            self.assertEqual(record["source_inventory"], release.LEGACY_INVENTORY)
            self.assertEqual(record["candidate_inventory"], release.LEGACY_INVENTORY)
            self.assertEqual(record["base_inventory"], release.CURRENT_INVENTORY)
            self.assertEqual(record["bridge_inventory"], release.CURRENT_INVENTORY)

            invalid = dict(record, candidate_inventory=release.CURRENT_INVENTORY)
            with self.assertRaisesRegex(release.ReleaseError, "mixes source"):
                release.parse_release_record(serialize_record("v2", invalid))

    def test_bridge_refresh_derives_inventory_from_new_protected_base(self):
        with tempfile.TemporaryDirectory() as directory:
            fixture = GitFixture(directory)
            current = fixture.main
            process = fixture.git.show(current, "docs/PROCESS.md").decode()
            legacy_process = process.replace(
                "Skill inventory contract: five-v2",
                "Skill inventory contract: three-v1",
            )
            remove = release.package_paths(release.CURRENT_INVENTORY) - release.package_paths(
                release.LEGACY_INVENTORY
            )
            source = rewrite_commit(
                fixture.git, current, remove=remove,
                files={"docs/PROCESS.md": legacy_process},
                message="Earlier three-Skill source",
            )
            legacy_base = rewrite_commit(
                fixture.git, source, files={"base.txt": b"legacy base"},
                message="Earlier three-Skill protected base",
            )
            prepared = release.prepare_revisions(
                fixture.git, source, legacy_base, "1.1.0", REPOSITORY,
                release.LEGACY_INVENTORY, release.LEGACY_INVENTORY,
            )
            files = {
                path: fixture.git.show(current, path)
                for path in release.package_paths(release.CURRENT_INVENTORY)
            }
            files["docs/PROCESS.md"] = process
            new_base = rewrite_commit(
                fixture.git, legacy_base, files=files,
                message="Later five-Skill protected base",
            )
            refreshed = release.rebuild_bridge(
                fixture.git, prepared, new_base,
                release.Version.parse("1.1.0"), REPOSITORY,
            )
            self.assertEqual(refreshed.source_inventory, release.LEGACY_INVENTORY)
            self.assertEqual(refreshed.base_inventory, release.CURRENT_INVENTORY)
            release.validate_inventory(
                fixture.git, refreshed.candidate_sha, release.LEGACY_INVENTORY,
            )
            release.validate_inventory(
                fixture.git, refreshed.bridge_sha, release.CURRENT_INVENTORY,
            )
            self.assertEqual(
                fixture.git.run(
                    "diff", "--name-only", new_base, refreshed.bridge_sha,
                ).splitlines(),
                [],
            )
            self.assertEqual(fixture.git.tree(refreshed.bridge_sha), fixture.git.tree(new_base))


    def test_native_release_transition_lineage_cases_match_production(self):
        fixture = json.loads(
            (ROOT / "tests/fixtures/native_release_transition.json").read_text()
        )
        records = {case["id"]: case["body"] for case in fixture["valid_records"]}
        with patch.dict(os.environ, {"RELEASE_APP_ID": fixture["release_app_id"]}):
            parsed = {
                case_id: release.parse_versioned_release_record(body)[1]
                for case_id, body in records.items()
            }
        inventory_fields = (
            "source_inventory", "candidate_inventory",
            "base_inventory", "bridge_inventory",
        )
        for case in fixture["lineage_cases"]:
            with self.subTest(case=case["id"]):
                validator = case["validator"]
                if validator == "parse_versioned_release_record":
                    record = dict(parsed[case["record"]])
                    for field in inventory_fields:
                        record[field] = case[field]
                    body = serialize_record("v2", record)
                    with patch.dict(
                        os.environ,
                        {"RELEASE_APP_ID": fixture["release_app_id"]},
                    ):
                        if case["expected"] == "accept":
                            version, observed = release.parse_versioned_release_record(body)
                            self.assertEqual(version, "v2")
                            for field in inventory_fields:
                                self.assertEqual(observed[field], case[field])
                        else:
                            with self.assertRaisesRegex(
                                release.ReleaseError, re.escape(case["error"]),
                            ):
                                release.parse_versioned_release_record(body)
                    continue
                if validator == "prepare_revisions":
                    with tempfile.TemporaryDirectory() as directory:
                        repo = GitFixture(directory)
                        process = repo.git.show(repo.main, "docs/PROCESS.md").decode()
                        legacy_process = process.replace(
                            "Skill inventory contract: five-v2",
                            "Skill inventory contract: three-v1",
                        )
                        remove = release.package_paths(
                            release.CURRENT_INVENTORY
                        ) - release.package_paths(release.LEGACY_INVENTORY)
                        source = rewrite_commit(
                            repo.git, repo.main, remove=remove,
                            files={"docs/PROCESS.md": legacy_process},
                            message="Older eligible three-Skill source",
                        )
                        files = {
                            path: repo.git.show(repo.main, path)
                            for path in release.package_paths(release.CURRENT_INVENTORY)
                        }
                        files["docs/PROCESS.md"] = repo.git.show(
                            repo.main, "docs/PROCESS.md",
                        )
                        base = rewrite_commit(
                            repo.git, source, files=files,
                            message="Newer five-Skill protected base",
                        )
                        prepared = release.prepare_revisions(
                            repo.git, source, base, "1.1.0", REPOSITORY,
                        )
                        self.assertEqual(
                            (prepared.source_inventory, prepared.base_inventory),
                            (release.LEGACY_INVENTORY, release.CURRENT_INVENTORY),
                        )
                        release.validate_inventory(
                            repo.git, prepared.candidate_sha, release.LEGACY_INVENTORY,
                        )
                        release.validate_inventory(
                            repo.git, prepared.bridge_sha, release.CURRENT_INVENTORY,
                        )
                    continue
                with tempfile.TemporaryDirectory() as directory:
                    repo = GitFixture(directory)
                    if validator in {"validate_inventory", "validate_package_metadata"}:
                        if "mutation" in case:
                            mutation = case["mutation"]
                            current = (repo.root / mutation["path"]).read_text()
                            self.assertIn(mutation["old"], current)
                            revision = rewrite_commit(
                                repo.git, repo.main,
                                files={
                                    mutation["path"]: current.replace(
                                        mutation["old"], mutation["new"],
                                    ),
                                },
                                message="Mutated package metadata",
                            )
                            files = {
                                path: repo.git.show(revision, path)
                                for path in release.metadata_paths(case["source_inventory"])
                            }
                            with self.assertRaisesRegex(
                                release.ReleaseError, re.escape(case["error"]),
                            ):
                                release.validate_package_metadata(
                                    files, release.Version.parse("1.0.0"),
                                    REPOSITORY, case["source_inventory"],
                                )
                        else:
                            revision = rewrite_commit(
                                repo.git, repo.main,
                                remove=set(case.get("observed_paths_removed", [])),
                                files={
                                    path: b"unexpected package content\n"
                                    for path in case.get("observed_paths_added", [])
                                },
                                message="Mutated package contents",
                            )
                            with self.assertRaisesRegex(
                                release.ReleaseError, re.escape(case["error"]),
                            ):
                                release.validate_inventory(
                                    repo.git, revision, case["source_inventory"],
                                )
                    elif validator == "validate_catalog_promotion":
                        catalog = release._load_catalog(repo.git, repo.main)
                        current = release.catalog_with_release(
                            catalog, REPOSITORY,
                            release.Version.parse("1.0.0"), "v1.0.0",
                        )
                        base = rewrite_commit(
                            repo.git, repo.main,
                            files={
                                release.CATALOG:
                                    json.dumps(current, indent=2) + "\n",
                            },
                            message="Catalog selects v1.0.0",
                        )
                        orphan = repo.git.commit_tree(
                            repo.git.tree(repo.initial), [],
                            "Disconnected v1.1.0 candidate",
                        )
                        repo.git.run("tag", "v1.1.0", orphan)
                        base_with_orphan = repo.git.commit_tree(
                            repo.git.tree(base), [base, orphan],
                            "PR base includes disconnected release",
                        )
                        expected = release.catalog_with_release(
                            current, REPOSITORY,
                            release.Version.parse("1.1.0"), "v1.1.0",
                        )
                        integration = rewrite_commit(
                            repo.git, base_with_orphan,
                            files={
                                release.CATALOG:
                                    json.dumps(expected, indent=2) + "\n",
                            },
                            message="Backward catalog promotion",
                        )
                        with self.assertRaisesRegex(
                            release.ReleaseError, re.escape(case["error"]),
                        ):
                            release.validate_catalog_promotion(
                                repo.git, base_with_orphan, integration,
                                lambda *_: None, REPOSITORY,
                            )
                    else:
                        self.fail(f"Unknown lineage validator: {validator}")

    def test_native_release_transition_candidate_validation_cases_match_production(self):
        fixture = json.loads(
            (ROOT / "tests/fixtures/native_release_transition.json").read_text()
        )
        required = {"v1-preparation", "v2-preparation"}
        exercised = set()
        for case in fixture["classification_cases"]:
            if case["id"] not in required:
                continue
            with self.subTest(case=case["id"]):
                self.assertIs(case.get("candidate_validation_required"), True)
                with patch.dict(os.environ, {"RELEASE_APP_ID": fixture["release_app_id"]}):
                    _, record = release.parse_versioned_release_record(case["body"])
                head = record["bridge_sha"]
                checks = check_rows(71, 72)
                for candidate_step in (False, True):
                    api = APIGitHub(ci_evidence_responses(
                        "owner/repo", head, run=71, job=72,
                        candidate=True, candidate_step=candidate_step,
                    ))
                    if candidate_step:
                        release._ci_evidence(
                            api, checks, [release.CI_CONTEXT], head,
                            retained=False, candidate=True,
                        )
                    else:
                        with self.assertRaisesRegex(
                            release.ReleaseError,
                            "Required integration or candidate validation step did not pass",
                        ):
                            release._ci_evidence(
                                api, checks, [release.CI_CONTEXT], head,
                                retained=False, candidate=True,
                            )
                exercised.add(case["id"])
        self.assertEqual(exercised, required)


class LifecycleFixtureTests(unittest.TestCase):
    def setUp(self):
        self.fixture = json.loads(
            (ROOT / "tests/fixtures/readiness_lifecycle.json").read_text()
        )
        self.records = {record["id"]: record for record in self.fixture["records"]}
        self.aliases = {
            record["alias"]: record for record in self.fixture["records"]
        }
        fixture = self

        class LookupGitHub:
            repository = fixture.fixture["repository"]

            def api(self, path, **kwargs):
                key = path.removeprefix(f"/repos/{self.repository}/")
                if key.startswith("issues/comments/"):
                    return fixture.records[int(key.split("/")[2])]
                raise AssertionError((path, kwargs))

        self.github = LookupGitHub()
        self.git = Mock()
        self.integration = self.fixture["integration"]
        self.git.blob_sha.return_value = self.integration["threat_model_blob"]

    def test_readiness_lifecycle_fixture_cases(self):
        pr = self.fixture["pull_request"]
        for case in self.fixture["cases"]:
            comments = [self.aliases[alias] for alias in case["record_aliases"]]
            self.git.run.return_value = "\n".join(case["merge_message_lines"])
            with self.subTest(case=case["id"]), patch(
                "native_skill_release.validate_inventory",
            ):
                if case["expected"]["valid"]:
                    result = release._accepted_review_v2(
                        self.git, self.github, pr,
                        self.integration["base"], self.integration["head"],
                        self.integration["tree"], comments,
                    )
                    self.assertEqual(result["acceptance_protocol"], 2)
                    self.assertIn(
                        result["acceptance"],
                        {
                            comment["identity"] for comment in comments
                            if comment["kind"] == "acceptance"
                        },
                    )
                else:
                    with self.assertRaisesRegex(
                        release.ReleaseError,
                        re.escape(case["expected"]["error"]),
                    ):
                        release._accepted_review_v2(
                            self.git, self.github, pr,
                            self.integration["base"], self.integration["head"],
                            self.integration["tree"], comments,
                        )

    def test_authorization_lookup_records_stay_outside_selected_lifecycle(self):
        for alias in ("exception_authorization", "integration_authorization"):
            self.assertIn(alias, self.aliases)
        for case in self.fixture["cases"]:
            self.assertNotIn("exception_authorization", case["record_aliases"])
            self.assertNotIn("integration_authorization", case["record_aliases"])

    def test_owner_account_boundary_rejects_non_owner_merge_actor(self):
        pr = {**self.fixture["pull_request"], "merged_by": {"id": 1}}
        with self.assertRaisesRegex(
            release.ReleaseError, "Missing Owner merge authorization",
        ):
            release._accepted_review(
                self.git, self.github, pr, self.integration["base"],
                self.integration["head"], self.integration["tree"],
            )


class HistoricalTransportTests(unittest.TestCase):
    def setUp(self):
        self.git = release.GitRepository(ROOT)
        self.payload = historical_transport()
        self.api_payload = historical_api()
        self.github = HistoricalGitHub(
            self.payload, self.git, api_payload=self.api_payload,
        )

    def test_issue_82_acceptance_identity_matches_issue_83_record(self):
        pr = self.github.prs[82]
        merged = pr["merge_commit_sha"]
        self.assertEqual(merged, ISSUE_82_MERGE)
        base, head = self.git.parents(merged)
        accepted = release._accepted_review(
            self.git, self.github, pr, base, head, self.git.tree(merged),
        )
        expected = release.HISTORICAL_ACCEPTANCE_IDENTITY[ISSUE_82_MERGE]
        self.assertEqual(accepted["acceptance"], expected)
        self.assertEqual(accepted["acceptance_protocol"], 1)
        self.assertTrue(accepted["historical_acceptance"])
        self.assertEqual(accepted["compatibility_reference"], ISSUE_82_MERGE)
        self.assertEqual(accepted["compatibility_baseline"], ISSUE_82_MERGE)
        evidence_id = accepted["compatibility_reference_evidence"]
        self.assertEqual(accepted["compatibility_baseline_evidence"], evidence_id)
        record = release.historical_compatibility_record(evidence_id, ISSUE_82_MERGE)
        self.assertEqual(record["revision"], ISSUE_82_MERGE)

        with patch.dict(os.environ, {"RELEASE_APP_ID": "6204972"}):
            version, record = release.parse_versioned_release_record(
                self.github.prs[83]["body"]
            )
        self.assertEqual(version, "v1")
        self.assertEqual(record["source_pr"], "82")
        self.assertEqual(record["source_sha"], ISSUE_82_MERGE)
        self.assertEqual(record["source_acceptance"], expected)

        comment = self.github.comments[7849028684]
        import hashlib
        digest = hashlib.sha256(comment["body"].encode()).hexdigest()
        self.assertEqual(expected, f"issuecomment-7849028684:{digest}")

    def test_historical_compatibility_references_bind_observation_chain(self):
        observation_revision = "7d4c601f1bd11092c845d7f0380b9686ac6ef7f6"
        observation_comments = (7593354098, 7595705422, 7595730515)
        for merged, (expected, issue, comment, digest, job) in release.HISTORICAL_ACCEPTANCE.items():
            reference = (release.HOST_QUALIFICATION if expected in (64, 66, 68)
                         else merged)
            evidence_id = release.HISTORICAL_REFERENCE_EVIDENCE[reference]
            record = release.historical_compatibility_record(evidence_id, reference)
            self.assertEqual(record["revision"], reference)
            self.assertEqual(record["inventory"], release.LEGACY_INVENTORY)
            self.assertEqual(record["hosts"], SUPPORTED_HOSTS)
            self.assertEqual(record["observation_revision"], observation_revision)
            self.assertEqual(record["observation_comments"], observation_comments)
            self.assertTrue(record["approved_reuse"])
        for pair in (
            ("historical:BASELINE", release.HOST_QUALIFICATION),
            ("historical:BASELINE", ISSUE_82_MERGE),
        ):
            with self.assertRaisesRegex(release.ReleaseError, "does not bind the reference"):
                release.historical_compatibility_record(*pair)

    def test_issue_83_preparation_and_v1_1_2_release_remain_verifiable(self):
        environment = {
            "RELEASE_APP_ID": "6204972",
            "RELEASE_APP_SLUG": "development-process-release-dbyon",
            "OPERATION": "publish",
            "GITHUB_TOKEN": "historical",
            "APP_TOKEN": "historical",
        }
        with patch.dict(os.environ, environment):
            version, record = release.parse_versioned_release_record(
                self.github.prs[83]["body"]
            )
        self.assertEqual(version, "v1")
        self.assertEqual(record["preparation_pr"], "83")
        self.assertEqual(record["candidate_sha"], V112_TARGET)
        prepared = release._prepared(record)
        release.validate_prepared_lineage(
            self.git, prepared, release.Version.parse("1.1.2"), REPOSITORY,
        )
        self.assertEqual(self.git.resolve("refs/tags/v1.1.2"), V112_TARGET)
        release.validate_inventory(
            self.git, V112_TARGET, release.LEGACY_INVENTORY,
        )

        native = self.github.releases[488328006]
        release.validate_release_record(
            {**native, "resolved_target_sha": V112_TARGET},
            release_id=488328006, tag="v1.1.2", target_sha=V112_TARGET,
        )

        controller = release.ReleaseController(ROOT, REPOSITORY)
        controller.github = self.github
        with patch.dict(os.environ, environment):
            self.assertTrue(controller._verify_preparation_record(
                record, 83, 155371683042, [release.CI_CONTEXT],
                allow_durable_evidence=True,
            ))
            published = controller.verify_published(
                488328006, "v1.1.2", V112_TARGET,
            )
        self.assertEqual(published["preparation_record"], record)
        self.assertEqual(published["resolved_target_sha"], V112_TARGET)
        self.assertIn("gh release verify passed", published["attestation_result"])

    def test_issue_84_catalog_transport_and_first_parent_chain_remain_verifiable(self):
        pr = self.github.prs[84]
        merged = pr["merge_commit_sha"]
        self.assertEqual(merged, ISSUE_84_MERGE)
        data = json.loads(pr["body"].split(release.PROMOTION_MARKER)[-1])
        self.assertEqual(data["target"], V112_TARGET)
        self.assertEqual(data["release_id"], 488328006)
        self.assertEqual(data["preparation_pr"], "83")
        self.assertEqual(self.git.parents(pr["head"]["sha"]), [pr["base"]["sha"]])
        self.assertEqual(self.git.tree(merged), self.git.tree(pr["head"]["sha"]))
        self.assertEqual(data["tree"], self.git.tree(merged))

        expected_catalog = release.catalog_with_release(
            release._load_catalog(self.git, pr["base"]["sha"]),
            REPOSITORY, release.Version.parse("1.1.2"), "v1.1.2",
        )
        actual_catalog = json.loads(self.git.show(merged, release.CATALOG))
        self.assertEqual(actual_catalog, expected_catalog)

        with patch.dict(os.environ, {
                "RELEASE_APP_SLUG": "development-process-release-dbyon",
                "RELEASE_APP_ID": "6204972"}):
            source, checks = release._verify_source_eligibility(
                self.git, self.github, merged, merged, [release.CI_CONTEXT],
            )
        self.assertEqual(source["number"], 84)
        self.assertEqual(
            source["acceptance"],
            release.HISTORICAL_ACCEPTANCE_IDENTITY[ISSUE_82_MERGE],
        )
        self.assertEqual(source["inventory"], release.LEGACY_INVENTORY)
        self.assertEqual(source["revision_inventory"], release.LEGACY_INVENTORY)
        self.assertEqual(checks, data["checks"])


if __name__ == "__main__":
    unittest.main()
