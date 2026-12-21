"""光学实验台的静态场景。纹理在内存生成，独立于光场数值和标定单位。"""
from functools import lru_cache

import numpy as np
import pyvista as pv


def _sheet(length, width, height, center, repeat=(1.,1.)):
    """朝上的矩形只需两个三角形。贴图重复次数控制螺孔密度。"""
    uv = np.array([[0,0],[1,0],[1,1],[0,1]],dtype=float)
    points = np.column_stack(((uv-.5)*[length,width],np.full(4,height)))
    points[:,0] += center
    mesh = pv.PolyData(points,[3,0,1,2,3,0,2,3])
    mesh.active_texture_coordinates = (uv*repeat).astype("f")
    return mesh


def _texture(rgb, repeat=False):
    tile = pv.numpy_to_texture(np.ascontiguousarray(np.clip(rgb,0,255),dtype=np.uint8))
    tile.SetInterpolate(True)
    tile.SetMipmap(True)
    tile.SetRepeat(repeat)
    return tile


@lru_cache(maxsize=2)
def _steel(dark):
    """一格沉孔与金属拉丝。共用的只读像素不保存任何渲染窗口。"""
    y,x=np.mgrid[-48:48,-48:48]/96.
    radius=np.hypot(x,y)
    light=(x+y*.8)/np.maximum(radius,.001)
    grain=np.random.default_rng(17).normal(0,1.6,(96,1))
    base=np.array((62,83,104) if dark else (154,177,192),float)
    color=base + grain[...,None] + np.zeros((*radius.shape,1))
    edge=np.clip((.149-radius)*90,0,1)
    core=np.clip((.118-radius)*110,0,1)
    bevel=base*.78+(light*68.)[...,None]
    bore=np.array((23,41,59))+(15.*light)[...,None]
    color += (bevel-color)*edge[...,None]
    return color+(bore-color)*core[...,None]


def _shadow(length,width,dark):
    """用圆角矩形距离场模拟台面下的柔和接触阴影，边缘过渡到背景色。"""
    x=np.linspace(-1.25*length,1.25*length,480)[None,:]
    y=np.linspace(-1.9*width,1.9*width,256)[:,None]
    dx=np.maximum(np.abs(x-4)-length*.49,0.)
    dy=np.maximum(np.abs(y+5)-width*.48,0.)
    d2=dx**2+dy**2
    falloff=.23*np.exp(-d2/(.24*width)**2)+.25*np.exp(-d2/(.067*width)**2)
    tint=np.array((1,6,11) if dark else (32,55,72),float)
    rgb=np.broadcast_to(tint,(*falloff.shape,3))
    return _texture(np.dstack((rgb,falloff*(198 if dark else 214))))


class BenchEnvironment:
    """台面、包边、脚垫和接触阴影共用少量图元。切面和播放不会重建环境。"""

    def __init__(self, scene, length):
        self.actors=[]
        self._materials={}
        self._textures={}
        center=length*.5
        self.length=max(118.,length*1.08+12.)
        self.width=max(134.,min(218.,.32*length+38.))
        a,b=self.length,self.width
        pitch=max(12.5,a/48.)
        count=(max(6,round(a/pitch)),max(6,round(b/pitch)))

        def add(name,mesh,day,night,**kwargs):
            actor=scene.add_mesh(mesh,name="bench_"+name,color=day,pickable=False,
                                 reset_camera=False,render=False,**kwargs)
            # 相机定位只参考原有光学场景，装饰不会改变侧视与正视的焦点。
            actor.SetUseBounds(False)
            self.actors.append(actor)
            self._materials[name]=(actor,day,night)
            return actor

        def plate(z,dx,dy,dz,y=0.):
            return pv.Cube(center=(center,y,z),x_length=dx,y_length=dy,z_length=dz)

        self.floor=add("shadow",_sheet(2.5*a,3.8*b,-25.,center),"white","white",
                       lighting=False,culling="back")
        feet=[pv.Cylinder(center=(center+u*a,v*b,-21.5),direction=(0,0,1),
                          radius=min(9.,a*.05),height=7.,resolution=24)
              for u in (-.4,.4) for v in (-.36,.36)]
        add("feet",pv.merge(feet,merge_points=False),"#223446","#0d1a2a",ambient=.45)
        add("body",plate(-13.,a-1,b-1,11.),"#39516b","#1a3046",ambient=.58,specular=.18)
        add("rim",plate(-7.2,a,b,2.2),"#bcd1df","#517088",ambient=.55,specular=.28)
        add("trim",plate(-16.5,a-1.1,b-.85,1.),"#81adbd","#299ba9",lighting=False)
        self.top=add("surface",_sheet(a,b,-6.06,center,count),"white","white",
                     lighting=False,culling="back")
        # 底座与台面交界处的暗边，与半透明光场保持距离。
        add("seat",plate(-6.025,length*1.05+2,78,.06),"#6e879a","#283e54",lighting=False)
        self.material=""

    def apply(self, style, base_z):
        for actor in self.actors:
            actor.SetPosition(0,0,base_z)
            actor.SetVisibility(style!="plain")
        if style=="plain" or style==self.material:
            return
        dark=style=="night"
        if style not in self._textures:
            self._textures[style]=(_texture(_steel(dark),True),_shadow(self.length,self.width,dark))
        self.top.texture,self.floor.texture=self._textures[style]
        self.floor.ForceTranslucentOn()
        for actor,day,night in self._materials.values():
            actor.prop.color=night if dark else day
        self.material=style
