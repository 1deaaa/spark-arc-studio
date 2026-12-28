import {defineAsyncComponent,defineComponent,h,shallowRef,type Component} from 'vue';
import {useI18n} from 'vue-i18n';
import SparkLoaderAnimation from '@/components/share/SparkLoaderAnimation.vue';

const waiting=defineComponent({
  inheritAttrs:false,
  setup(){
    const {t}=useI18n();
    return ()=>h('div',{role:'status','aria-label':t('loadingArt.busy'),style:{margin:'auto'}},
      [h(SparkLoaderAnimation,{style:{width:'128px'}})]);
  },
});

// 各工作页独立重试，避免一次网络失败迫使用户刷新有未保存内容的工作台。
export function workspaceView(loader:()=>Promise<{default:Component}>){
  return defineComponent({
    inheritAttrs:false,
    setup(_,{attrs,slots}){
      const {t}=useI18n();
      const failed=defineComponent({
        inheritAttrs:false,
        setup:()=>()=>h('div',{role:'alert',style:{margin:'auto',padding:'16px'}},[
          h('p',t('loadingArt.unavailable')),
          h('button',{type:'button',style:{cursor:'pointer',padding:'8px'},onClick:()=>{page.value=createPage();}},
            t('common.retry')),
        ]),
      });
      const createPage=()=>defineAsyncComponent({
        loader:async()=>(await loader()).default,
        delay:180,
        loadingComponent:waiting,
        errorComponent:failed,
      });
      const page=shallowRef(createPage());
      return ()=>h(page.value,attrs,slots);
    },
  });
}
