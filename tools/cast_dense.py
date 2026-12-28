"""Build the dense, editable edition from one Blender 4.5 control mesh."""
import bpy
import numpy as np
import sys
from pathlib import Path

def coords(data):
    x=np.empty((len(data),3),'f')
    data.foreach_get('co',x.ravel())
    return x

def tag_of(o):
    return o.name.partition('_')[2].split('.')[0]

def density(o):
    n=o.name
    if 'detail_level' in o:return int(o['detail_level'])
    if n=='Anatomy.MotionSuit':return 3
    if n.startswith(('UnderFilm.','Trainer.','HandDetail.','Glove.','BareLeg.')):return 3
    if n.startswith('Ribbon.') and not n.endswith('.Edge'):return 3
    if n.startswith(('Liner.','Nail.','Bodice.3','Exposed.','Thigh.','Shorts.','Stocking.','Boot.')):return 2
    if n.startswith(('Tide_','Scarf','Robe.Cowl.')) and n.endswith(('.Petal','.Fabric','.1','.-1')):return 2
    if not o.data.materials or not o.data.materials[0]:return 0
    material=o.data.materials[0].name
    tag=tag_of(o)
    if '服饰 · 4K' in material:
        if tag in ('Arm','DressedBody','Leg','Jacket','Footwear','Pleated','Vinyl','Lapel','Waistband','Bell','UpperSkirt','Train','IridescentBack','Hood'):return 3
        return 2
    if '发丝 · 4K' in material:
        return 2 if n.startswith(('Bangs_','Flow_','TempleLock','Curl.')) else 1
    if tag in ('Neck','Arm') and len(o.data.vertices)>640:return 2
    return 0

def relief(o,level):
    m=o.data
    name=tag_of(o)
    body=o.name=='Anatomy.MotionSuit'
    material=m.materials[0].name
    fabric='服饰 · 4K' in material
    if not (body or fabric or o.name.startswith(('HandDetail.','Glove.','BareLeg.'))):return
    pts=coords(m.vertices)
    normal=np.empty_like(pts)
    m.vertices.foreach_get('normal',normal.ravel())
    # Local textile relief, not a world-space noise bump. The amplitudes
    # are in metres and fixed in the rest mesh before skinning.
    for base in range(0,len(pts),80000):
        p=pts[base:base+80000]
        n=normal[base:base+len(p)]
        x,y,z=p.T*1000
        u=abs(x)
        if name in ('Arm','Bell'):
            a=np.arctan2(z-1352.,30.-y)
            elbow=np.exp(-((u-347.)/42.)**2)
            cuff=np.exp(-((u-521.)/25.)**2)
            dis=.00088*elbow*np.sin(.28*u+3*np.cos(a))+.00053*cuff*np.cos(16*a-.19*u)
            dis+=.00012*np.sin(39*a+u*.011)
        elif name in ('DressedBody','Jacket','Lapel','Vinyl','Waistband','Hood','Train','Pleated','UpperSkirt','IridescentBack'):
            a=np.arctan2(x,10-y)
            flank=np.clip(u/87,0,1)**1.7
            dis=.00066*flank*np.exp(-((z-1094)/80)**2)*np.cos(.18*z+4*np.sin(a*3))
            dis+=.00031*np.sin(a*24+z*.028)*np.exp(-((z-949)/144)**2)
            dis+=.00011*np.sin(a*76+z*.005)
        elif body or o.name.startswith('BareLeg.'):
            dis=-.00135*np.exp(-((z-592+3*np.sin(x*.05))/4.)**2)*np.clip(-n[:,1],0,1)
            dis+=.00093*np.exp(-((z-559.)/9.)**2)*np.exp(-((u-54.)/18)**2)*np.clip(-n[:,1],0,1)
            dis-=.00092*np.exp(-((z-566.-.06*(u-54))/5.)**2)*np.clip(n[:,1],0,1)
            dis-=.00093*np.exp(-((u-352.-.2*(z-1352))/5.)**2)*np.exp(-((z-1352)/27.)**2)*np.clip(-n[:,1],0,1)
            dis+=.00069*np.exp(-((z-1363+.18*(u-44.))/3.)**2)*np.exp(-((u-53)/34)**2)*np.clip(-n[:,1],0,1)
        elif o.name.startswith(('HandDetail.','Glove.')):
            dis=-.00036*np.exp(-((u-574.-.08*(y-30))/1.85)**2)
            dis+=.00031*np.sin(y*.37)*np.exp(-((u-631)/19.)**2)*np.clip(n[:,2],0,1)
        elif name=='Footwear':
            dis=.00042*np.sin(z*.41+np.sin(x*.08)*3)*np.exp(-((z-123)/24)**2)
        else:continue
        p+=n*dis[:,None]
    m.vertices.foreach_set('co',pts.ravel())
    m.update()
def subdivide(o,level):
    m=o.data
    # The only UV map needed for shading is the active map. Reference cameras
    # and original control UVs remain available in the editable control file.
    unused=[uv.name for uv in m.uv_layers if not uv.active_render]
    for name in unused:m.uv_layers.remove(m.uv_layers[name])
    bpy.context.view_layer.objects.active=o
    mod=o.modifiers.new('高模 · 曲面','SUBSURF')
    mod.levels=level
    mod.render_levels=level
    mod.quality=4
    mod.uv_smooth='PRESERVE_BOUNDARIES'
    bpy.ops.object.modifier_move_to_index(modifier=mod.name,index=0)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    relief(o,level)
    o['实算细分级数']=level
    o['实体多边形数']=len(o.data.polygons)

def measure(objects):
    faces=verts=tris=0
    for o in objects:
        m=o.data
        verts+=len(m.vertices)
        faces+=len(m.polygons)
        tris+=len(m.loops)-2*len(m.polygons)
    return dict(vertices=verts,polygons=faces,triangles=tris)


def build(src,dst):
    bpy.ops.wm.open_mainfile(filepath=str(src),load_ui=False,use_scripts=False)
    bpy.context.preferences.filepaths.save_version=0
    sc=bpy.context.scene
    main=sc.view_layers['01 游戏装束']
    fit=sc.view_layers['05 形体与关节']
    done=set()
    stats={}
    for layer in (main,fit):
        bpy.context.window.view_layer=layer
        layer.update()
        bpy.ops.object.select_all(action='DESELECT')
        obs=[o for o in layer.objects if o.type=='MESH' and o.visible_get(view_layer=layer)]
        for obj in obs:
            if obj in done:continue
            done.add(obj)
            if obj.data.shape_keys:
                mod=obj.modifiers.new('面部 · 保留表情拓扑','SUBSURF')
                mod.levels=1
                mod.render_levels=2
            elif density(obj):
                subdivide(obj,density(obj))
        stats[layer.name]=measure(obs)
    bpy.context.window.view_layer=main
    rig=next(o for o in main.objects if o.type=='ARMATURE')
    main.objects.active=rig
    rig.select_set(True)
    rig['高模']='衣服、人体与手已细分。面部保留表情拓扑，形体可通过视图层单独查看。'
    sc.render.filepath='//renders/'
    dst.parent.mkdir(exist_ok=True,parents=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(dst),compress=True,relative_remap=False)
    print('Baked',dst.name,stats,measure(done),flush=True)

if __name__=='__main__':
    source,output,*names=sys.argv[sys.argv.index('--')+1:]
    for name in names:build(Path(source)/name,Path(output)/name)
