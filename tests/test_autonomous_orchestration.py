"""Behavioral regressions for autonomous orchestration and release transition."""
from __future__ import annotations

import base64
import importlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
release = importlib.import_module("native_skill_release")

from test_native_skill_release import ControlledGitHub, GitFixture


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


def historical_transport() -> dict:
    payload = "".join(HISTORICAL_TRANSPORT_B85).encode("ascii")
    return json.loads(zlib.decompress(base64.b85decode(payload)).decode("utf-8"))


def check_rows() -> list[dict]:
    return [{
        "name": release.CI_CONTEXT,
        "state": "SUCCESS",
        "bucket": "pass",
        "link": "https://github.com/owner/repo/actions/runs/1/job/2",
        "workflow": "CI",
    }]


def serialize_record(version: str, record: dict[str, str]) -> str:
    start, end = release.RECORD_MARKERS[version]
    return "\n\n".join(
        [start, *(f"{key}={value}" for key, value in record.items()), end]
    )


def record_body(version: str = "v2", *, bridge: str = "2" * 40,
                base: str = "1" * 40) -> str:
    prepared = release.PreparedRevision(
        "a" * 40, "b" * 40, "c" * 40, "d" * 40,
        bridge, "e" * 40, base, "f" * 40, None,
        release.LEGACY_INVENTORY, release.LEGACY_INVENTORY,
    )
    run = {
        "id": 1,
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
            prepared, release.Version.parse("1.2.0"), 83, 155371683042,
            "v1.1.2", release.COMPATIBILITY_DISPOSITION, 82,
            [check_rows()[0]["link"]], check_rows(), check_rows(),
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


class HistoricalGitHub:
    """Replay immutable PR transport while leaving external evidence to callers."""

    def __init__(self, payload: dict, git_repo):
        self.repository = REPOSITORY
        self.git = git_repo
        self.prs = {item["number"]: item for item in payload["pull_requests"]}
        self.comments = {item["id"]: item for item in payload["comments"]}
        self.releases = {item["id"]: item for item in payload["releases"]}

    def api(self, path, **kwargs):
        key = path.removeprefix(f"/repos/{self.repository}/")
        if key.startswith("commits/") and key.endswith("/pulls"):
            sha = key.split("/")[1]
            return [pr for pr in self.prs.values() if pr["merge_commit_sha"] == sha]
        if key.startswith("pulls/"):
            return self.prs[int(key.split("/")[1])]
        if key.startswith("issues/comments/"):
            return self.comments[int(key.split("/")[2])]
        if key.startswith("releases/"):
            return self.releases[int(key.split("/")[1])]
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
        self.baseline = self.restore_current(self.legacy, self.hub.source)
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
               head: str | None = None) -> dict:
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
            "head": {"sha": head or self.proposed},
            "substantive_tree": self.git.tree(head or self.proposed),
        }

    def test_unchanged_contract_reuses_previously_qualified_reference(self):
        source = self.source(
            self.baseline, "issuecomment-9001",
            self.baseline, "issuecomment-9001",
        )
        self.assertEqual(
            self.controller._compatibility(source, self.proposed),
            release.COMPATIBILITY_DISPOSITION,
        )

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
            pass_hosts=SUPPORTED_HOSTS,
        )
        source = self.source(
            self.proposed, "issuecomment-9102",
            self.baseline, "issuecomment-9001",
            compatibility="focused-pass:issuecomment-9102",
            affected_hosts=["Codex"],
        )
        changes = (
            {"user": {"id": 1}},
            {"updated_at": "2026-01-02T00:00:00Z"},
            {"issue_url": f"https://api.github.com/repos/{self.hub.repository}/issues/1"},
            {"created_at": "2026-01-04T00:00:00Z",
             "updated_at": "2026-01-04T00:00:00Z"},
        )
        for change in changes:
            with self.subTest(change=change), patch.dict(valid, change):
                with self.assertRaises(release.ReleaseError):
                    self.controller._compatibility(source, self.proposed)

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
            pass_hosts=SUPPORTED_HOSTS,
        )
        for line in ("Codex: PASS", "Threat model: " + self.git.blob_sha(
                self.proposed, "docs/THREAT_MODEL.md")):
            incomplete["body"] = original.replace(line + "\n", "")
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

    def test_protocol_one_equal_timestamp_semantics_are_preserved(self):
        evidence = {
            "verdict": "READY",
            "base": self.base,
            "head": self.head,
            "tree": self.tree,
            "independent_review": "accepted",
            "orchestrator_inspection": "accepted",
            "required_ci": "passed",
            "checks": [{"name": release.CI_CONTEXT}],
            "compatibility": "reuse",
        }
        comment = self.comment(1070, "acceptance", evidence, self.merged_at)
        api = CommentsAPI("owner/repo", [comment])
        selected = release._accepted_review(
            self.git, api, self.pr, self.base, self.head, self.tree,
        )
        self.assertEqual(selected["acceptance_protocol"], 1)
        self.assertEqual(selected["acceptance_created_at"], self.merged_at)


class ReleaseRecordTransitionTests(unittest.TestCase):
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
        for version in ("v1", "v2"):
            body = (
                'Catalog qualification: {"misleading":"promotion marker"}\n\n'
                + record_body(version, bridge=bridge, base=base)
            )
            pr = {
                "number": 83,
                "user": {"login": "fixture[bot]"},
                "merged_by": {"id": 41898282},
                "body": body,
            }
            git = Mock()
            git.first_parent_contains.return_value = True
            git.run.return_value = release._seal(body)
            with self.subTest(version=version), \
                    patch.dict(os.environ, {
                        "RELEASE_APP_SLUG": "fixture", "RELEASE_APP_ID": "19"}), \
                    patch("native_skill_release.declared_inventory",
                          return_value=release.LEGACY_INVENTORY), \
                    patch("native_skill_release.validate_inventory"), \
                    patch("native_skill_release._source_pr",
                          return_value=(pr, base, bridge)), \
                    patch("native_skill_release.validate_prepared_lineage"), \
                    patch("native_skill_release._app_check",
                          side_effect=release.ReleaseError("candidate validation reached")), \
                    patch("native_skill_release.catalog_with_release") as catalog:
                with self.assertRaisesRegex(release.ReleaseError, "candidate validation"):
                    release._verify_source_eligibility(
                        git, Mock(), "a" * 40, "a" * 40, [release.CI_CONTEXT],
                    )
                catalog.assert_not_called()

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
                sorted(release.metadata_paths(release.CURRENT_INVENTORY)),
            )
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
                sorted(release.metadata_paths(release.CURRENT_INVENTORY)),
            )


class HistoricalTransportTests(unittest.TestCase):
    def setUp(self):
        self.git = release.GitRepository(ROOT)
        self.payload = historical_transport()
        self.github = HistoricalGitHub(self.payload, self.git)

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

    def test_issue_83_preparation_and_v1_1_2_release_remain_verifiable(self):
        with patch.dict(os.environ, {"RELEASE_APP_ID": "6204972"}):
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
                "RELEASE_APP_ID": "6204972"}), \
                patch("native_skill_release._app_check"), \
                patch("native_skill_release._operation_evidence"), \
                patch("native_skill_release._publication_evidence"), \
                patch("native_skill_release._ci_evidence"):
            source, checks = release._verify_source_eligibility(
                self.git, self.github, merged, merged, [release.CI_CONTEXT],
            )
        self.assertEqual(
            source["acceptance"],
            release.HISTORICAL_ACCEPTANCE_IDENTITY[ISSUE_82_MERGE],
        )
        self.assertEqual(source["inventory"], release.LEGACY_INVENTORY)
        self.assertEqual(source["revision_inventory"], release.LEGACY_INVENTORY)
        self.assertEqual(checks, data["checks"])


if __name__ == "__main__":
    unittest.main()
