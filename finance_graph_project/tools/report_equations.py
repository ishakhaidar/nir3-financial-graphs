"""Native editable Office Math equations used by the report; no equation images."""
from copy import deepcopy
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

def el(tag,*children):
    n=OxmlElement('m:'+tag)
    for c in children: n.append(deepcopy(c))
    return n

def r(text):
    n=el('r'); p=el('rPr'); sty=el('sty');sty.set(qn('m:val'),'p');p.append(sty);n.append(p)
    wp=OxmlElement('w:rPr')
    for tag,attrs in [('rFonts',{'ascii':'Cambria Math','hAnsi':'Cambria Math'}),('sz',{'val':'28'}),('color',{'val':'000000'})]:
        node=OxmlElement('w:'+tag)
        for key,val in attrs.items():node.set(qn('w:'+key),val)
        wp.append(node)
    n.append(wp)
    t=el('t');t.text=text;t.set(qn('xml:space'),'preserve');n.append(t)
    return n

def seq(*x):
    a=[]
    for v in x:
        if isinstance(v,str): a.append(r(v))
        elif isinstance(v,list):a.extend(v)
        else:a.append(v)
    return a

def group(tag,x):return el(tag,*seq(x))
def sub(x,s):return el('sSub',group('e',x),group('sub',s))
def sup(x,s):return el('sSup',group('e',x),group('sup',s))
def subsup(x,a,b):return el('sSubSup',group('e',x),group('sub',a),group('sup',b))
def frac(a,b):return el('f',group('num',a),group('den',b))
def accent(x,ch):
    pr=el('accPr');c=el('chr');c.set(qn('m:val'),ch);pr.append(c)
    return el('acc',pr,group('e',x))
def delim(x,beg='|',end='|'):
    pr=el('dPr')
    for tag,value in [('begChr',beg),('endChr',end)]:
        c=el(tag);c.set(qn('m:val'),value);pr.append(c)
    return el('d',pr,group('e',x))
def sqrt(x):
    pr=el('radPr');hide=el('degHide');hide.set(qn('m:val'),'1');pr.append(hide)
    return el('rad',pr,el('deg'),group('e',x))
def summ(s,x):
    pr=el('naryPr');ch=el('chr');ch.set(qn('m:val'),'∑');pr.append(ch)
    loc=el('limLoc');loc.set(qn('m:val'),'subSup');pr.append(loc)
    lower,upper=s.split(',…,')
    return el('nary',pr,group('sub',lower),group('sup',upper),group('e',x))

def eq(name):
    ri=sub('r','i,t');pi=sub('P','i,t');pit=sub('P','i,t−1')
    sigma=sub(accent('Σ','̂'),'t');wt=sup('w','T')
    if name=='returns': a=seq(ri,' = ',frac(pi,pit),' − 1')
    elif name=='edge': a=seq(sub('E','t'),' = ',delim(seq('(i, j) : i < j, ',delim(sub('ρ','ij,t')),' ≥ τ, ',sub('ρ','ij,t'),' ∈ ℝ'),'{','}'))
    elif name=='density':a=seq(sub('d','t'),' = ',frac(seq('2',sub('m','t')),'n(n−1)'),',    ',sub('C','D,i,t'),' = ',frac(sub('k','i,t'),'n−1'))
    elif name=='exposure':
        # Native piecewise function, with a left brace and two aligned rows.
        mp=el('mPr');mcs=el('mcs');mc=el('mc');mcp=el('mcPr')
        count=el('count');count.set(qn('m:val'),'2');mcp.append(count)
        jc=el('mcJc');jc.set(qn('m:val'),'left');mcp.append(jc)
        mc.append(mcp);mcs.append(mc);mp.append(mcs);mat=el('m',mp)
        for val,cond in [(frac('1',sqrt(delim('c'))),'i ∈ c'),(r('0'),'i ∉ c')]:
            mat.append(el('mr',group('e',val),group('e',cond)))
        pr=el('dPr')
        for tag,val in [('begChr','{'),('endChr','')]:
            e=el(tag);e.set(qn('m:val'),val);pr.append(e)
        a=seq(sub('B','ci'),' = ',el('d',pr,el('e',mat)))
    elif name=='scale':a=seq('Q = ',frac('n','K'),sup('B','T'),'B,    s = max(',frac(seq('tr(',sigma,')'),'n'),', ',sup('10','−12'),')')
    elif name=='objective':
        a=seq(sub('min','w ∈ ℝⁿ'),'  ',wt,sigma,'w + λs ',wt,'Qw,    ',sub('w','i'),' ≥ 0,    ',summ('i=1,…,n',sub('w','i')),' = 1')
    elif name=='psd':a=seq(sup('x','T'),'Qx = ',frac('n','K'),sup('‖Bx‖','2'),' ≥ 0,    ',frac('tr(Q)','n'),' = 1')
    elif name=='turnover':a=seq(sub('L','e'),' = ',summ('i=1,…,n',delim(seq(subsup('w','i,e','∗'),' − ',sub(accent('w','̃'),'i,e')))),',    ',sub('κ','e'),' = ',frac('b','10 000'),sub('L','e'))
    elif name=='net':a=seq(sub('g','t'),' = ',summ('i=1,…,n',seq(sub('w','i,t−1'),sub('r','i,t'))),',    ',sub('r','p,t'),' = (1−',sub('κ','t−1'),')(1+',sub('g','t'),') − 1')
    elif name=='drift':a=seq(sub(accent('w','̃'),'i,t'),' = ',frac(seq(sub('w','i,t−1'),'(1+',sub('r','i,t'),')'),seq('1+',sub('g','t'))))
    elif name=='cagr':a=seq(sub('R','N'),' = ',frac(sub('V','N'),sub('V','0')),' − 1,    ',sub('R','ann'),' = ',sup(seq('(',frac(sub('V','N'),sub('V','0')),')'),frac('252','N')),' − 1')
    elif name=='vol':a=seq(sub('σ','ann'),' = ',sqrt('252'),sqrt(frac(summ('t=1,…,N',sup(seq('(',sub('r','p,t'),'−',sub(accent('r','̄'),'p'),')'),'2')),'N−1')))
    elif name=='sharpe':a=seq('S = ',frac(seq('252(',sub(accent('r','̄'),'p'),' − ',sub('r','f,d'),')'),sub('σ','ann')),',    ',sub('r','f,d'),' = ',sup(seq('(1+',sub('r','f,a'),')'),frac('1','252')),' − 1')
    elif name=='mdd':a=seq('MDD = ',sub('min','1≤t≤N'),' (',frac(sub('V','t'),seq(sub('max','0≤u≤t'),sub('V','u'))),' − 1)')
    else: raise KeyError(name)
    return el('oMath',*a)
