"""Readable report-scale diagrams of the existing implementation (PNG/SVG/PDF)."""
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, FancyBboxPatch, FancyArrowPatch, Ellipse, Polygon, Circle

OUT=Path(__file__).resolve().parents[1]/'docs/diagrams'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'svg.fonttype':'none'})
C='#172b3a'; F='#f5f7f9'

def canvas(h):
    fig,ax=plt.subplots(figsize=(6.5,h))
    fig.subplots_adjust(left=0,right=1,top=1,bottom=0)
    ax.set(xlim=(0,6.5),ylim=(0,h)); ax.axis('off')
    return fig,ax

def box(ax,x,y,w,h,text,size=10,rounded=False):
    patch=FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0.02',facecolor=F,edgecolor=C,lw=1) if rounded else Rectangle((x,y),w,h,facecolor=F,edgecolor=C,lw=1)
    ax.add_patch(patch); ax.text(x+w/2,y+h/2,text,ha='center',va='center',fontsize=size,linespacing=1.45)

def line(ax,points,dashed=False):
    ax.plot(*zip(*points),color=C,lw=.9,ls='--' if dashed else '-')

def arrow(ax,a,b,label=None,dashed=False):
    ax.add_patch(FancyArrowPatch(a,b,arrowstyle='->',mutation_scale=10,color=C,lw=.9,linestyle='--' if dashed else '-'))
    if label:
        ax.text((a[0]+b[0])/2,(a[1]+b[1])/2+.08,label,ha='center',va='bottom',fontsize=9,bbox=dict(facecolor='white',edgecolor='none',pad=1))

def save(fig,name):
    OUT.mkdir(exist_ok=True)
    # Reflow vertically while keeping type at its original physical point size.
    target={'architecture':4.9,'classes':5.1,'use_cases':4.9,'sequence':6.4,'activity':5.5}[name]
    original=fig.get_figheight()
    for ax in fig.axes:
        for patch in ax.patches:
            if isinstance(patch,Circle):patch.set_height(patch.width*original/target)
    fig.set_size_inches(6.5,target)
    for ext in ['png','svg','pdf']:
        fig.savefig(OUT/f'{name}.{ext}',dpi=300,facecolor='white',bbox_inches='tight',pad_inches=.05)
    plt.close(fig)

def diamond(ax,x,y,w,h,text):
    ax.add_patch(Polygon([(x,y+h/2),(x+w/2,y+h),(x+w,y+h/2),(x+w/2,y)],facecolor=F,edgecolor=C,lw=1))
    ax.text(x+w/2,y+h/2,text,ha='center',va='center',fontsize=9,linespacing=1.3)

# Architecture: explicit component boundaries keep call paths legible at 16 cm.
fig,ax=canvas(6.6)
box(ax,.1,5.8,2.9,.65,'Yahoo Finance\nИсторические цены')
box(ax,3.5,5.8,2.9,.65,'Синтетическая демонстрация\ndynamic_graph.demo_data',9.5)
box(ax,.1,4.7,2.9,.72,'Загрузка и очистка\ndata_loader, data_cleaning',9.5)
box(ax,3.5,4.7,2.9,.72,'Параметры и шесть вкладок\napp.py, Streamlit',10)
arrow(ax,(1.55,5.8),(1.55,5.42)); arrow(ax,(4.95,5.8),(4.95,5.42))
arrow(ax,(3,5.06),(3.5,5.06))
line(ax,[(4.95,4.7),(4.95,4.3)])
line(ax,[(.95,4.3),(5.55,4.3)])
for x in [.95,3.25,5.55]: arrow(ax,(x,4.3),(x,3.95))
box(ax,.05,2.7,1.9,1.25,'Корреляции\nи графы\ncorrelation,\ndynamic_ui',9.5)
box(ax,2.3,2.7,1.9,1.25,'Прежние\nпортфели\nportfolio.py\nPyPortfolioOpt',9.5)
box(ax,4.55,2.7,1.9,1.25,'Сравнение\nпортфелей\nresearch_ui.py',9.5)
box(ax,.05,1.2,1.9,1.05,'Окна, сообщества\ndynamic_graph\nГрафики: graph_viz',9)
arrow(ax,(1,2.7),(1,2.25))
box(ax,4.55,1.2,1.9,1.05,'Хронология\nbacktest.py\nГрафовые веса:\ngraph_portfolio.py',9)
arrow(ax,(5.5,2.7),(5.5,2.25))
arrow(ax,(4.55,1.72),(1.95,1.72),'Граф обучающего окна')
box(ax,2.3,.15,4.15,.62,'Результаты: таблицы, графики, CSV / ZIP',9.5)
arrow(ax,(5.5,1.2),(5.5,.77))
ax.text(.1,.42,'Хранение в памяти:\nDataFrame, session_state',fontsize=9,va='center')
save(fig,'architecture')

fig,ax=canvas(6.6)
def cls(x,y,w,h,name,fields):
    ax.add_patch(Rectangle((x,y),w,h,facecolor=F,edgecolor=C,lw=1))
    ax.text(x+w/2,y+h-.23,name,ha='center',va='center',fontsize=10)
    line(ax,[(x,y+h-.48),(x+w,y+h-.48)])
    ax.text(x+.12,y+h-.65,fields,va='top',fontsize=9,linespacing=1.65)
cls(.08,3.55,2.78,2.9,'Snapshot','start, end: Timestamp\ncorrelation: DataFrame\ngraph: Graph\nadded, removed: set\nsign_changed: set\nundefined_pairs: int')
cls(3.55,3.0,2.87,3.45,'GraphPortfolioResult','weights: Series\ncovariance: DataFrame\nsnapshot: Snapshot\nexposure: DataFrame\nvariance: float\ngraph_penalty: float\nobjective, scale: float\nsolver_message: str')
arrow(ax,(3.55,4.65),(2.86,4.65)); ax.text(3.2,4.78,'1',ha='center',fontsize=9)
cls(.08,.35,2.78,2.55,'BacktestResult','daily: DataFrame\nweights: DataFrame\nrebalances: DataFrame\nmetrics: DataFrame\nconfig: dict')
ax.text(4.98,2.62,'BacktestResult хранит\nсводные таблицы,\nа не объекты расчёта.',ha='center',va='center',fontsize=9,linespacing=1.35)
box(ax,3.55,1.65,2.87,.55,'GraphOptimizationError',9.5)
box(ax,3.55,.45,2.87,.55,'ValueError',10)
line(ax,[(4.985,1.65),(4.985,1.15)])
ax.add_patch(Polygon([(4.9,1.15),(5.07,1.15),(4.985,1.0)],facecolor='white',edgecolor=C,lw=1))
ax.text(5.15,1.28,'наследование',fontsize=8.5,va='center')
save(fig,'classes')

fig,ax=canvas(6.8)
ax.add_patch(Rectangle((1.55,.05),4.85,6.45,fill=False,edgecolor=C,lw=1))
ax.text(4,6.62,'Анализатор финансовых графов',ha='center',fontsize=11)
ax.add_patch(Circle((.68,3.9),.17,fill=False,edgecolor=C,lw=1))
line(ax,[(.68,3.73),(.68,3.05)]); line(ax,[(.18,3.5),(1.18,3.5)])
line(ax,[(.68,3.05),(.25,2.52)]);line(ax,[(.68,3.05),(1.12,2.52)])
ax.text(.68,2.26,'Исследователь',ha='center',fontsize=9)
labels=['Выбрать язык интерфейса','Загрузить цены или демонстрацию','Просмотреть цены и корреляции','Исследовать временные графы','Оптимизировать портфель','Сопоставить методы и веса','Выполнить проверку по времени','Экспортировать результаты']
for i,label in enumerate(labels):
    y=6.0-i*.76
    ax.add_patch(Ellipse((4.1,y),4.25,.55,facecolor=F,edgecolor=C,lw=.9))
    ax.text(4.1,y,label,ha='center',va='center',fontsize=9.5)
    line(ax,[(1.18,3.5),(1.98,y)])
save(fig,'use_cases')

fig,ax=canvas(7.5)
xs=[.75,2.4,4.05,5.72]
for x,label in zip(xs,['Интерфейс\nresearch_ui','Проверка\nwalk_forward','Веса\nfit_graph_portfolio','Граф и оценка\nковариации']):
    box(ax,x-.72,6.7,1.44,.65,label,8.5)
    line(ax,[(x,.35),(x,6.7)],True)
arrow(ax,(xs[0],6.35),(xs[1],6.35),'Данные, параметры')
ax.add_patch(Rectangle((1.95,1.45),4.48,4.5,fill=False,edgecolor=C,lw=1))
ax.text(2.02,5.78,'цикл [метод; дата исполнения]',fontsize=9,va='center',bbox=dict(facecolor='white',edgecolor='none',pad=1))
arrow(ax,(xs[1],5.35),(xs[2],5.35),'Прошлое окно W')
arrow(ax,(xs[2],4.7),(xs[3],4.7),'Граф, Ledoit-Wolf')
arrow(ax,(xs[3],4.05),(xs[2],4.05),'Снимок, ковариация',True)
ax.add_patch(Rectangle((3.5,2.7),2.6,.9,facecolor='white',edgecolor=C,lw=.8))
ax.text(4.8,3.15,'Равные веса либо SLSQP;\nпроверка допустимости весов',ha='center',va='center',fontsize=9,linespacing=1.5)
arrow(ax,(xs[2],2.42),(xs[1],2.42),'Веса / явная ошибка',True)
ax.text(2.55,1.83,'Издержки; следующие доходности; дрейф',fontsize=8.5,bbox=dict(facecolor='white',edgecolor='none',pad=1))
arrow(ax,(xs[1],1.02),(xs[0],1.02),'BacktestResult',True)
ax.text(3.4,.15,'Ответы показаны пунктиром; будущие данные в оценку окна не входят.',ha='center',fontsize=8.5)
save(fig,'sequence')

fig,ax=canvas(8.0)
ax.add_patch(Circle((3.1,7.77),.08,color=C))
diamond(ax,1.9,6.68,2.4,.82,'Входные данные\nкорректны?')
arrow(ax,(3.1,7.69),(3.1,7.5))
box(ax,1.4,5.68,3.4,.6,'Прошлое окно: граф и ковариация',9.5,True)
arrow(ax,(3.1,6.68),(3.1,6.28),'да')
box(ax,1.4,4.65,3.4,.6,'Равные веса либо решение задачи',9.5,True)
arrow(ax,(3.1,5.68),(3.1,5.25))
diamond(ax,1.9,3.48,2.4,.82,'Веса допустимы?')
arrow(ax,(3.1,4.65),(3.1,4.3))
box(ax,.08,4.55,1.12,1.18,'Явная\nошибка;\nпрервать\nрасчёт',9)
line(ax,[(1.9,7.09),(.63,7.09),(.63,5.73)]);arrow(ax,(.63,5.95),(.63,5.73))
ax.text(1.35,7.2,'нет',fontsize=9)
line(ax,[(1.9,3.89),(.63,3.89),(.63,4.55)]);arrow(ax,(.63,4.3),(.63,4.55))
ax.text(1.35,3.99,'нет',fontsize=9)
box(ax,1.4,2.45,3.4,.62,'Исполнение после задержки; издержки',9.5,True)
arrow(ax,(3.1,3.48),(3.1,3.07),'да')
box(ax,1.4,1.42,3.4,.62,'Следующие доходности и дрейф весов',9.5,True)
arrow(ax,(3.1,2.45),(3.1,2.04))
diamond(ax,2.1,.42,2,.65,'Есть ещё даты?')
arrow(ax,(3.1,1.42),(3.1,1.07))
line(ax,[(4.1,.745),(5.05,.745),(5.05,5.98)]);arrow(ax,(5.05,5.98),(4.8,5.98))
ax.text(4.45,.85,'да',fontsize=9)
box(ax,5.25,.42,1.15,.65,'Показатели\nи экспорт',9,True)
line(ax,[(3.1,.42),(3.1,.15),(5.82,.15)]);arrow(ax,(5.82,.15),(5.82,.42))
ax.text(4.1,.2,'нет',fontsize=9)
arrow(ax,(5.82,1.07),(5.82,1.37))
ax.add_patch(Circle((5.82,1.5),.12,fill=False,edgecolor=C,lw=1))
ax.add_patch(Circle((5.82,1.5),.075,color=C))
save(fig,'activity')
print('Five report-scale diagrams saved as PNG (300 dpi), SVG and PDF.')
