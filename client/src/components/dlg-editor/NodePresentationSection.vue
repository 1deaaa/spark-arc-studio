<template>
  <div class="node-presentation-section" v-if="canUsePresentationTools && isDialogueSelected">
    <ui-collapse default-expanded-names="presentation-main">
      <ui-collapse-item name="presentation-main">
        <template #header>
          <span class="presentation-section-title">
            <ui-icon :component="Images" size="16" />
            <span>{{ t('nodeEditor.presentation.visualNovel') || '演出画面' }}</span>
          </span>
        </template>

        <div class="presentation-content-stack">
          <DialogueImages v-if="currentDialogueNode && presentationManifest" :project="projectStore.currentProject"
            :key="JSON.stringify([projectStore.currentProject,sceneStore.currentFilePath,currentDialogueNode.id])"
            :node="currentDialogueNode" :assets="manifestAssets" :characters="characterNames"/>
          <!-- 手动选图和上传不依赖生图服务。 -->
          <div class="presentation-field-group">
            <div class="field-label-row">
              <span class="field-label">{{ t('nodeEditor.presentation.background') }}</span>
            </div>
            <ui-select
              :value="currentBackgroundId || null"
              size="small"
              clearable
              filterable
              :options="backgroundAssetOptions"
              :placeholder="t('nodeEditor.presentation.backgroundLibrarySelect')"
              @update:value="setDialoguePresentationValue('bg', $event || null)"
            />
            
            <div v-if="currentBackgroundId" class="background-preview-box">
              <img
                v-if="currentBackgroundPreviewUrl && !backgroundPreviewFailed"
                :src="currentBackgroundPreviewUrl" :style="{objectPosition:framePosition(currentBackgroundAsset?.focus)}"
                :alt="t('nodeEditor.presentation.background')"
                @error="backgroundPreviewFailed = true"
              />
              <div v-else class="background-preview-placeholder">
                <span>{{ t('nodeEditor.presentation.backgroundPreviewUnavailable') }}</span>
              </div>
            </div>
            <FrameCrop v-if="currentBackgroundPreviewUrl && !backgroundPreviewFailed" compact
              :key="currentBackgroundPreviewUrl" :src="currentBackgroundPreviewUrl" :name="currentBackgroundId" :focus="currentBackgroundAsset?.focus"/>

            <div class="action-button-row">
              <ui-button
                size="tiny"
                secondary
                :disabled="backgroundUploading || presentationGenerationBusy"
                :loading="backgroundUploading"
                @click="triggerBackgroundUpload"
              >
                <template #icon><ui-icon :component="Upload" /></template>
                {{ t('nodeEditor.presentation.uploadBackground') }}
              </ui-button>
              <ui-button
                v-if="currentBackgroundId"
                size="tiny"
                secondary
                type="warning"
                :disabled="backgroundUploading || presentationGenerationBusy"
                @click="clearDialogueBackground"
              >
                <template #icon><ui-icon :component="Eraser" /></template>
                {{ t('nodeEditor.presentation.clearBackground') }}
              </ui-button>
            </div>
            <input
              ref="backgroundFileInputRef"
              type="file"
              accept="image/png,image/jpeg,image/webp"
              style="display: none;"
              @change="onBackgroundFileChange"
            />
          </div>

          <!-- 显式立绘选择 -->
          <div class="presentation-field-group">
            <div class="field-label-row">
              <span class="field-label">{{ t('nodeEditor.presentation.explicitSprite') }}</span>
            </div>
            <ui-select
              :value="currentSpriteId || null"
              size="small"
              clearable
              filterable
              :options="characterSpriteAssetOptions"
              :placeholder="t(needsSprite ? 'nodeEditor.presentation.chooseSprite' : 'nodeEditor.presentation.explicitSpritePlaceholder')"
              @update:value="setDialoguePresentationValue('sprite', $event || null)"
            />
            <small v-if="needsSprite">{{ t('nodeEditor.presentation.ambiguousSpeaker') }}</small>
            <details v-if="characterSpriteAssetOptions.length || openTrack==='sprite'" ref="portraitShelf" class="illustration-shelf" @toggle="toggleShelf('sprite')">
              <summary>{{ t('nodeEditor.presentation.browsePortraits') }}</summary>
              <template v-if="openTrack==='sprite'">
                <small v-if="refreshing" role="status">{{ t('plates.loading') }}</small>
                <button v-else-if="!presentationManifest" type="button" @click="refreshShelf">{{ t('common.retry') }}</button>
                <IllustrationShelf v-else v-model="candidate" :assets="manifestAssets" :disabled="presentationGenerationBusy || applying"
                  :portrait="{ label: castLabels.label, preferred: speakerId }" :base="assetBase">
                  <template #default>
                    <p>{{ currentDialogueNode?.txt }}</p>
                    <ui-button size="small" :loading="applying" :disabled="presentationGenerationBusy || applying || alreadyBound"
                      @click="applyPicture">{{ t(alreadyBound ? 'imageTrial.same' : 'nodeEditor.presentation.usePortrait') }}</ui-button>
                  </template>
                </IllustrationShelf>
              </template>
            </details>
          </div>

          <!-- 完整场景插图（整合区） -->
          <div v-if="visualIllustrationEnabled || currentIllustrationId || hasPreviousPicture" class="presentation-field-group illustration-group">
            <div class="field-label-row">
              <span class="field-label">{{ t('nodeEditor.presentation.illustration') }}</span>
            </div>

            <small v-if="pictureHidden" class="picture-note">{{ t('plates.hidden') }}</small>
            <small v-else-if="!currentIllustrationId && hasPreviousPicture" class="picture-note">
              {{ incoming?.kind==='varies' ? t('plates.varies') : t('plates.carry',{name:previousPictureName}) }}
            </small>
            <details v-if="visualIllustrationEnabled" ref="shelf" class="illustration-shelf" @toggle="toggleShelf('illustration')">
              <summary>{{ t('plates.reuse') }}</summary>
              <template v-if="openTrack==='illustration'">
                <small v-if="refreshing" role="status">{{ t('plates.loading') }}</small>
                <button v-else-if="!presentationManifest" type="button" @click="refreshShelf">{{ t('common.retry') }}</button>
                <IllustrationShelf v-else v-model="candidate" :assets="manifestAssets" :disabled="presentationGenerationBusy || applying"
                  :base="assetBase">
                  <template #default="{picture}">
                    <p>{{ currentDialogueNode?.txt }}</p>
                    <FrameCrop :key="picture.url" compact :src="picture.url" :name="picture.name"/>
                    <ui-button size="small" :loading="applying" :disabled="presentationGenerationBusy || applying || alreadyBound"
                      @click="applyPicture">{{ t(alreadyBound ? 'imageTrial.same' : 'plates.apply') }}</ui-button>
                  </template>
                </IllustrationShelf>
              </template>
            </details>

            <div class="action-button-row">
              <ui-button
                v-if="visualIllustrationEnabled"
                size="tiny"
                secondary
                :disabled="illustrationUploading || presentationGenerationBusy"
                :loading="illustrationUploading"
                @click="triggerIllustrationUpload"
              >
                <template #icon><ui-icon :component="Upload" /></template>
                {{ t('nodeEditor.presentation.uploadIllustration') }}
              </ui-button>
              <ui-button
                v-if="currentIllustrationId"
                size="tiny"
                secondary
                :disabled="illustrationUploading || presentationGenerationBusy"
                @click="setDialoguePresentationValue('illustration',null)"
              >
                <template #icon><ui-icon :component="Eraser" /></template>
                {{ t(hasPreviousPicture ? 'plates.restore' : 'plates.unset') }}
              </ui-button>
              <ui-button v-if="hasPreviousPicture && !pictureHidden" size="tiny" secondary
                :disabled="presentationGenerationBusy" @click="setDialoguePresentationValue('illustration','clear')">
                {{ t('plates.hideHere') }}
              </ui-button>
            </div>
            <input
              ref="illustrationFileInputRef"
              type="file"
              accept="image/png,image/jpeg,image/webp"
              style="display: none;"
              @change="onIllustrationFileChange"
            />
          </div>

          <details class="paint-tools" @toggle="toggleGeneration">
            <summary>
              <Sparkles :size="15" aria-hidden="true"/> {{ t('plates.generate') }}
              <small v-if="backgroundGenerating || illustrationGenerating || illustrationConceptionGenerating" role="status">
                {{ t('common.generating') }}
              </small>
              <small v-else-if="currentIllustrationPending">{{ t('plates.pending') }}</small>
            </summary>
            <div v-if="generationVisited" class="presentation-content-stack">
              <!-- 唯一演出构思编辑框 -->
              <div class="presentation-field-group">
                <div class="field-label-row">
                  <span class="field-label">{{ t('nodeEditor.presentation.conceptionLabel') }}</span>
                  <ui-button
                    v-if="currentIllustrationPending"
                    size="tiny"
                    type="primary"
                    secondary
                    :disabled="!canGenerateIllustrationConception"
                    :loading="illustrationConceptionGenerating"
                    @click="generateIllustrationConceptionByAI"
                  >
                    <template #icon><ui-icon :component="Sparkles" /></template>
                    {{ t('nodeEditor.presentation.generateIllustrationConception') }}
                  </ui-button>
                </div>
                <ui-input
                  v-model:value="illustrationPrompt"
                  type="textarea"
                  size="small"
                  :autosize="{ minRows: 2, maxRows: 5 }"
                  :placeholder="t('nodeEditor.presentation.conceptionPlaceholder')"
                  @blur="saveIllustrationPrompt"
                />
              </div>

              <div v-if="visualIllustrationEnabled" class="participants-box">
                <div class="field-sublabel">{{ t('nodeEditor.presentation.participatingCharacters') }}</div>
                <ui-select
                  v-model:value="presentationCharacterIds"
                  multiple
                  clearable
                  filterable
                  size="small"
                  :options="characterSelectOptions"
                  :placeholder="t('nodeEditor.presentation.participatingCharactersPlaceholder')"
                  @update:value="savePresentationCharacters"
                />
              </div>

              <ArtHandoff :project="projectStore.currentProject" :prompt="illustrationPrompt" :scene="handoffScene"
                :pictures="handoffPictures" :branch-uncertain="uncertainPicture"
                :kinds="visualIllustrationEnabled ? ['background', 'scene_illustration'] : ['background']"
                :character-ids="presentationCharacterIds" />

              <!-- 生图模型选择 -->
              <div class="presentation-field-group">
                <div class="field-label-row">
                  <span class="field-label">{{ t('nodeEditor.presentation.imageModelLabel') }}</span>
                </div>
                <ui-select
                  v-model:value="selectedImageModelKey"
                  class="presentation-select"
                  size="small"
                  clearable
                  :loading="imageModelsLoading"
                  :disabled="presentationGenerationBusy"
                  :options="imageModelSelectOptions"
                  :placeholder="t('nodeEditor.presentation.imageModelPlaceholder')"
                />
                <ui-text v-if="!imageModelsLoading && availableImageModels.length === 0" depth="3" class="field-hint-text">
                  {{ t('nodeEditor.presentation.imageModelMissing') }}
                </ui-text>
              </div>

              <div class="action-button-row">
                <ui-button
                  size="tiny"
                  type="primary"
                  secondary
                  :disabled="!canGenerateBackground"
                  :loading="backgroundGenerating"
                  @click="generateBackgroundByAI"
                >
                  <template #icon><ui-icon :component="Sparkles" /></template>
                  {{ t('nodeEditor.presentation.generateBackground') }}
                </ui-button>
                <ui-button v-if="visualIllustrationEnabled"
                  size="tiny"
                  type="primary"
                  secondary
                  :disabled="!canGenerateIllustration"
                  :loading="illustrationGenerating"
                  @click="generateIllustrationByAI"
                >
                  <template #icon><ui-icon :component="Sparkles" /></template>
                  {{ t('nodeEditor.presentation.generateIllustration') }}
                </ui-button>
              </div>
            </div>
          </details>
        </div>
      </ui-collapse-item>
    </ui-collapse>
  </div>
</template>

<script setup lang="ts">
import { characterIdentity } from '@/services/characterIdentity';
import ArtHandoff from '@/components/share/ArtHandoff.vue';
import FrameCrop from './FrameCrop.vue';
import DialogueImages from './DialogueImages.vue';
import IllustrationShelf from './IllustrationShelf.vue';
import { computed, onBeforeUnmount, onDeactivated, onMounted, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { framePosition, indexPresentationAssets, presentationAssetUrl, resolveDialogueCharacterId } from '@/utils/playerPresentation';
import { UiCollapse, UiCollapseItem, UiSelect, UiInput, UiButton, UiIcon, UiText } from '@/components/controls';
import { Eraser, Images, Sparkles, Upload } from '@lucide/vue';
import bus from '@/eventBus';
import { useSceneStore } from '@/components/stores/sceneStore';
import { useProjectStore } from '@/components/stores/projectStore';
import { useCharacterStore } from '@/components/stores/characterStore';
import {
  fetchPresentationImageModels,
  fetchPresentationManifest,
  generatePresentationBackground,
  generatePresentationIllustrationConception,
  generatePresentationIllustration,
  uploadPresentationBackground,
  uploadPresentationIllustration,
  type PresentationAsset,
  type PresentationImageModel,
  type PresentationManifest,
  getPresentationErrorMessage,
} from '@/services/presentationService';
import { createStreamingTask, isAbortLikeError } from '@/utils/streamingRuntime';
import { type ArcDialogueNode, type ArcScene } from '@/services/arcParser';
import { sceneArtReferences } from '@/utils/sceneArtReferences';
import { backgroundAt, updateCues, illustrationPromptChange, incomingIllustration, isHiddenImage, cueText as normalizePresentationValue,
  type EditablePresentationKey, type EditablePresentationValue } from '@/services/dialogueCues';

const { t } = useI18n();
const sceneStore = useSceneStore();
const projectStore = useProjectStore();
const characterStore = useCharacterStore();

const backgroundFileInputRef = ref<HTMLInputElement | null>(null);
const illustrationFileInputRef = ref<HTMLInputElement | null>(null);
const backgroundUploading = ref(false);
const backgroundGenerating = ref(false);
const illustrationUploading = ref(false);
const illustrationGenerating = ref(false);
const illustrationConceptionGenerating = ref(false);
const backgroundPreviewFailed = ref(false);
const illustrationPrompt = ref('');
const imageModels = ref<PresentationImageModel[]>([]);
const imageModelsLoading = ref(false);
const selectedImageModelKey = ref<string | null>(null);
const presentationManifest = ref<PresentationManifest | null>(null);
const visualIllustrationEnabled = ref(false);
const presentationCharacterIds = ref<string[]>([]);
let presentationManifestRequestId = 0;
let localManifestRevision = 0;

const isNovelMode = computed(() => sceneStore.workspaceMode === 'novel');
const canUsePresentationTools = computed(() => !isNovelMode.value && !!projectStore.currentProject && !!sceneStore.currentScene);
const isDialogueSelected = computed(() => sceneStore.selectionType === 'dialogue' && !!currentDialogueNode.value);

const currentDialogueNode = computed<ArcDialogueNode | null>(() => {
  if (sceneStore.selectionType !== 'dialogue') return null;
  const node = sceneStore.currentNode;
  if (!node || typeof node !== 'object' || !('id' in node)) return null;
  return node as ArcDialogueNode;
});

function sceneArtwork(scene: ArcScene, node: ArcDialogueNode) {
  return {
    sceneName: scene.scene || '',
    sceneIntro: scene.intro || '',
    sceneConception: scene.thought || '',
    nodeText: String(node.txt || '').trim(),
  };
}

const handoffScene = computed(() => {
  const scene = sceneStore.currentScene as ArcScene | null;
  const node = currentDialogueNode.value;
  return scene && node ? sceneArtwork(scene, node) : undefined;
});

const currentPresentation = computed<Record<string, unknown>>(() => {
  const cue = currentDialogueNode.value?.show ?? currentDialogueNode.value?.presentation;
  return cue && typeof cue === 'object' ? cue as Record<string, unknown> : {};
});

const currentBackgroundId = computed(() => normalizePresentationValue(currentPresentation.value.bg));
const currentIllustrationId = computed(() => normalizePresentationValue(currentPresentation.value.illustration));
const pictureHidden = computed(() => isHiddenImage(currentIllustrationId.value));
const incoming = computed(() => currentDialogueNode.value
  ? incomingIllustration(sceneStore.currentScene?.dia ?? [],currentDialogueNode.value) : null);
const hasPreviousPicture = computed(() => incoming.value?.kind === 'varies' || !!incoming.value?.id);
const previousPictureName = computed(() => {
  const id = incoming.value?.kind === 'known' ? incoming.value.id : '';
  return resolveAsset.value(id,'scene_illustration')?.title || id;
});
const currentSpriteId = computed(() => normalizePresentationValue(currentPresentation.value.sprite));
const currentIllustrationPending = computed(() => (
  !normalizePresentationValue(currentPresentation.value.img ?? currentPresentation.value.illustration_prompt)
  && !currentIllustrationId.value
  && normalizePresentationValue(currentPresentation.value.pending ?? currentPresentation.value.illustration_pending).toLowerCase() === 'true'
));

const manifestAssets = computed<Record<string, PresentationAsset>>(() => {
  const assets = presentationManifest.value?.assets;
  return assets && typeof assets === 'object' ? assets : {};
});

const resolveAsset = computed(() => indexPresentationAssets(manifestAssets.value));
const castLabels = computed(() => characterIdentity(characterStore.list));
const needsSprite = computed(() => {
  const node = currentDialogueNode.value;
  return !currentSpriteId.value && typeof node?.chr !== 'number' &&
    castLabels.value.ambiguous(String(node?.speaker || node?.chr || ''));
});
const characterNames = computed(() => Object.fromEntries(characterStore.list.map(c => [c.id, c.name || ''])));
const currentBackgroundAsset = computed(() => resolveAsset.value(currentBackgroundId.value, 'background'));
const backdrop = computed(() => currentDialogueNode.value
  ? backgroundAt(sceneStore.currentScene?.dia ?? [], currentDialogueNode.value) : null);
const uncertainPicture = computed(() => backdrop.value?.kind === 'varies' || incoming.value?.kind === 'varies');
const handoffPictures = computed(() => sceneArtReferences(manifestAssets.value, {
  background: backdrop.value?.kind === 'known' ? backdrop.value.id : '',
  previous: incoming.value?.kind === 'known' ? incoming.value.id : '',
  sprite: currentSpriteId.value,
  cast: presentationCharacterIds.value,
}, projectStore.currentProject || ''));
const shelf = ref<HTMLDetailsElement>();
const portraitShelf = ref<HTMLDetailsElement>();
type PictureTrack = 'sprite' | 'illustration';
const openTrack = ref<PictureTrack>();
const assetBase = computed(() => '/api/presentation/' + encodeURIComponent(projectStore.currentProject) + '/assets');
const speakerId = computed(() => resolveDialogueCharacterId(currentDialogueNode.value, characterNames.value));
const candidate = ref('');
const applying = ref(false);
const refreshing = ref(false);
const candidateType = computed(() => openTrack.value === 'sprite' ? 'character_sprite' : 'scene_illustration');
const chosenAsset = computed(() => resolveAsset.value(candidate.value, candidateType.value));
const alreadyBound = computed(() => !!chosenAsset.value && chosenAsset.value === resolveAsset.value(
  openTrack.value === 'sprite' ? currentSpriteId.value : currentIllustrationId.value, candidateType.value));
async function refreshShelf() {
  refreshing.value = true;
  try { await loadPresentationManifest(); }
  finally { refreshing.value = false; }
}
function toggleShelf(track: PictureTrack) {
  const panel = track === 'sprite' ? portraitShelf.value : shelf.value;
  const other = track === 'sprite' ? shelf.value : portraitShelf.value;
  if (!panel?.open && openTrack.value !== track) return;
  candidate.value = '';
  openTrack.value = panel?.open ? track : undefined;
  if (!panel?.open) return;
  if (other?.open) other.open = false;
  if (!refreshing.value) void refreshShelf();
}
async function applyPicture() {
  const track = openTrack.value;
  if (!track || applying.value || presentationGenerationBusy.value || !chosenAsset.value || alreadyBound.value) return;
  const version = selectionVersion;
  applying.value = true;
  try {
    if (await setDialoguePresentationValue(track, candidate.value) && version === selectionVersion && openTrack.value === track) {
      const panel = track === 'sprite' ? portraitShelf.value : shelf.value;
      if (panel) panel.open = false;
      candidate.value = '';
    }
  } finally { applying.value = false; }
}
const currentBackgroundPreviewUrl = computed(() => (
  presentationAssetUrl(currentBackgroundAsset.value, '/api/presentation/' + encodeURIComponent(projectStore.currentProject) + '/assets')
));

const characterSpriteAssetOptions = computed(() => Object.values(manifestAssets.value)
  .filter(asset => asset && resolveAsset.value(asset.id, 'character_sprite') === asset)
  .sort((a, b) => String(b.createdAt || '').localeCompare(String(a.createdAt || '')))
  .map(asset => {
    const owner = castLabels.value.label(asset.characterId ?? '');
    const title = asset.title || asset.id;
    return { label: owner && owner !== title ? owner + ' · ' + title : title, value: asset.id };
  }));

const backgroundAssetOptions = computed(() => Object.values(manifestAssets.value)
  .filter(asset => asset?.library === true && resolveAsset.value(asset.id, 'background') === asset)
  .sort((a, b) => String(b.createdAt || '').localeCompare(String(a.createdAt || '')))
  .map(asset => ({
    label: asset.title || asset.id,
    value: asset.id,
  })));

const characterSelectOptions = computed(() =>
  characterStore.list.map(c => ({
    label: castLabels.value.label(c.id) || String(c.id),
    value: String(c.id),
  }))
);

const availableImageModels = computed(() => imageModels.value.filter(model => model.api_key_set !== false));

const imageModelSelectOptions = computed(() => availableImageModels.value.map(model => ({
  label: `${model.platform_name} · ${model.display_name || model.model_name}`,
  value: imageModelKey(model),
})));

const selectedImageModel = computed(() => availableImageModels.value
  .find(model => imageModelKey(model) === selectedImageModelKey.value) ?? null);

const presentationGenerationBusy = computed(() => (
  backgroundUploading.value || illustrationUploading.value
  || backgroundGenerating.value
  || illustrationGenerating.value
  || illustrationConceptionGenerating.value
));

const canGenerateBackground = computed(() =>
  !presentationGenerationBusy.value
  && !!projectStore.currentProject
  && !!illustrationPrompt.value.trim()
  && !!selectedImageModel.value
);

const canGenerateIllustration = computed(() =>
  !presentationGenerationBusy.value
  && visualIllustrationEnabled.value
  && !!projectStore.currentProject
  && !!illustrationPrompt.value.trim()
  && !!selectedImageModel.value
);

const canGenerateIllustrationConception = computed(() =>
  isDialogueSelected.value
  && visualIllustrationEnabled.value
  && currentIllustrationPending.value
  && !presentationGenerationBusy.value
);

watch(
  () => [
    currentDialogueNode.value,
    normalizePresentationValue(currentPresentation.value.img ?? currentPresentation.value.illustration_prompt),
    normalizePresentationList(currentPresentation.value.characters).join('|'),
  ],
  () => {
    illustrationPrompt.value = normalizePresentationValue(currentPresentation.value.img ?? currentPresentation.value.illustration_prompt);
    presentationCharacterIds.value = normalizePresentationList(currentPresentation.value.characters);
  },
  { immediate: true },
);

watch(currentBackgroundPreviewUrl, () => {
  backgroundPreviewFailed.value = false;
});

function normalizePresentationList(value: unknown): string[] {
  const values = Array.isArray(value) ? value : (value ? [value] : []);
  return Array.from(new Set(values.map(item => String(item || '').trim()).filter(Boolean)));
}

function imageModelKey(model: PresentationImageModel) {
  return `${model.platform_id}:${model.model_id}`;
}

function presentationErrorMessage(error: unknown, fallback: string) {
  return getPresentationErrorMessage(error, fallback);
}


function updateManifest(manifest: PresentationManifest | undefined | null) {
  if (manifest) {
    localManifestRevision += 1;
    presentationManifest.value = manifest;
    bus.emit('presentation-manifest-updated', {
      projectName: projectStore.currentProject,
      manifest,
    });
  }
}

const generationVisited = ref(false);
function toggleGeneration(event: Event) {
  if (!(event.currentTarget as HTMLDetailsElement).open) return;
  generationVisited.value = true;
  if (!imageModelsLoading.value && !imageModels.value.length) void loadPresentationImageModels();
}

async function loadPresentationImageModels() {
  if (isNovelMode.value) {
    imageModels.value = [];
    selectedImageModelKey.value = null;
    return;
  }
  imageModelsLoading.value = true;
  try {
    const result = await fetchPresentationImageModels();
    imageModels.value = Array.isArray(result.models) ? result.models : [];
    if (!selectedImageModelKey.value && availableImageModels.value.length > 0) {
      selectedImageModelKey.value = imageModelKey(availableImageModels.value[0]);
    }
  } catch (error: unknown) {
    imageModels.value = [];
    bus.emit('toast', { type: 'warning', message: presentationErrorMessage(error, t('nodeEditor.presentation.imageModelLoadFailed')) });
  } finally {
    imageModelsLoading.value = false;
  }
}

async function loadPresentationManifest() {
  if (!projectStore.currentProject || isNovelMode.value) {
    presentationManifest.value = null;
    visualIllustrationEnabled.value = false;
    return;
  }
  const requestId = ++presentationManifestRequestId;
  const revisionAtRequest = localManifestRevision;
  const projectName = projectStore.currentProject;
  try {
    const result = await fetchPresentationManifest(projectName);
    if (
      requestId !== presentationManifestRequestId
      || revisionAtRequest !== localManifestRevision
      || projectName !== projectStore.currentProject
      || isNovelMode.value
    ) return;
    presentationManifest.value = result.manifest || null;
    visualIllustrationEnabled.value = !!result.settings?.visualIllustration?.effectiveEnabled;
  } catch (_error: unknown) {
    if (requestId === presentationManifestRequestId && revisionAtRequest === localManifestRevision) {
      presentationManifest.value = null;
    }
  }
}

// 台词编号只在局部唯一。来回切换同一节点，也要作废上一次操作。
let selectionVersion = 0;
function invalidateSelection() {
  selectionVersion++;
  candidate.value = '';
  openTrack.value = undefined;
  if (portraitShelf.value) portraitShelf.value.open = false;
  if (shelf.value) shelf.value.open = false;
}
watch([() => projectStore.currentProject, () => sceneStore.currentFilePath,
  () => sceneStore.currentScene, currentDialogueNode], invalidateSelection, { flush:'sync' });
onBeforeUnmount(invalidateSelection);
onDeactivated(invalidateSelection);

function captureTarget() {
  const version = selectionVersion;
  const identity = sceneStore._currentStoryIdentity()?.key;
  const snapshot = () => JSON.stringify([
    currentDialogueNode.value?.txt, currentDialogueNode.value?.chr, currentDialogueNode.value?.speaker,
    currentPresentation.value, illustrationPrompt.value.trim(), presentationCharacterIds.value,
  ]);
  const before = snapshot();
  return () => {
    if (identity && identity === sceneStore._currentStoryIdentity()?.key && selectionVersion === version
        && before === snapshot() && sceneStore.conflict?.key !== identity) return true;
    bus.emit('toast', { type:'warning', message:t('nodeEditor.presentation.targetChanged') });
    return false;
  };
}

async function savePresentationBinding() {
  try {
    if (sceneStore._currentStoryIdentity() && await sceneStore.flushStorySave()) return true;
    bus.emit('toast', { type:'warning', message:t('nodeEditor.presentation.bindingSaveFailed') });
  } catch (error: unknown) {
    bus.emit('toast', { type:'warning', message:presentationErrorMessage(error, t('nodeEditor.presentation.bindingSaveFailed')) });
  }
  return false;
}

async function setDialoguePresentationValue(key: EditablePresentationKey, value: EditablePresentationValue) {
  const node = currentDialogueNode.value;
  if (!node) return false;
  sceneStore.updateCurrentDialogue(updateCues(node, { [key]: value }));
  return savePresentationBinding();
}

function triggerBackgroundUpload() {
  if (presentationGenerationBusy.value) return;
  if (!projectStore.currentProject) {
    bus.emit('toast', { type: 'warning', message: t('nodeEditor.presentation.projectRequired') });
    return;
  }
  backgroundFileInputRef.value?.click();
}

async function onBackgroundFileChange(event: Event) {
  const input = event.target as HTMLInputElement | null;
  const file = input?.files?.[0];
  if (input) input.value = '';
  const projectName = projectStore.currentProject;
  const targetNode = currentDialogueNode.value;
  if (!file || !projectName || !targetNode || presentationGenerationBusy.value) return;
  backgroundUploading.value = true;
  try {
    const stillCurrent = captureTarget();
    const result = await uploadPresentationBackground(projectName, file, file.name);
    if (!result.asset?.id) throw new Error(t('nodeEditor.presentation.uploadInvalidResult'));
    if (!stillCurrent()) return;
    updateManifest(result.manifest);
    if (!await setDialoguePresentationValue('bg', result.asset.id)) return;
    bus.emit('toast', { type: 'success', message: t('nodeEditor.presentation.uploadSuccess') });
  } catch (error: unknown) {
    bus.emit('toast', { type: 'error', message: presentationErrorMessage(error, t('nodeEditor.presentation.uploadFailed')) });
  } finally {
    backgroundUploading.value = false;
  }
}

async function clearDialogueBackground() {
  if (!await setDialoguePresentationValue('bg', null)) return;
  bus.emit('toast', { type: 'success', message: t('nodeEditor.presentation.clearSuccess') });
}

async function generateBackgroundByAI() {
  if (presentationGenerationBusy.value) return;
  const projectName = projectStore.currentProject;
  const targetNode = currentDialogueNode.value;
  const targetScene = sceneStore.currentScene as ArcScene | null;
  if (!projectName || !targetNode || !targetScene) return;
  const prompt = illustrationPrompt.value.trim();
  const model = selectedImageModel.value;
  if (!prompt || !model) return;

  backgroundGenerating.value = true;
  const task = createStreamingTask('production', {
    target: 'visual-background',
    text: t('nodeEditor.presentation.generateBackground'),
    progress: t('nodeEditor.presentation.generateBackground'),
    canCancel: true,
    statsMode: 'elapsed',
  });
  try {
    task.throwIfAborted();
    const stillCurrent = await prepareImage();
    if (!stillCurrent || !stillCurrent()) return;
    const result = await generatePresentationBackground(projectName, {
      prompt,
      title: targetNode.txt?.trim().slice(0, 18) || t('nodeEditor.presentation.generatedBackgroundTitle'),
      size: '1536x1024',
      platformId: Number(model.platform_id),
      modelId: Number(model.model_id),
      context: sceneArtwork(targetScene, targetNode),
    }, task.signal);
    task.throwIfAborted();
    if (!result.asset?.id) throw new Error(t('nodeEditor.presentation.uploadInvalidResult'));
    if (!stillCurrent()) return;
    updateManifest(result.manifest);
    if (!await setDialoguePresentationValue('bg', result.asset.id)) return;
    bus.emit('toast', { type: 'success', message: t('nodeEditor.presentation.generateSuccess') });
  } catch (error: unknown) {
    if (isAbortLikeError(error) || task.aborted) return;
    bus.emit('toast', { type: 'error', message: presentationErrorMessage(error, t('nodeEditor.presentation.generateFailed')) });
  } finally {
    task.dispose();
    backgroundGenerating.value = false;
  }
}

async function saveIllustrationPrompt() {
  const prompt = illustrationPrompt.value.trim();
  const node = currentDialogueNode.value;
  if (!node) return false;
  sceneStore.updateCurrentDialogue(updateCues(node, illustrationPromptChange(prompt)));
  return savePresentationBinding();
}

async function prepareImage() {
  const saved = saveIllustrationPrompt();
  const stillCurrent = captureTarget();
  return await saved ? stillCurrent : null;
}

function savePresentationCharacters() {
  setDialoguePresentationValue('characters', presentationCharacterIds.value.length > 0 ? presentationCharacterIds.value : null);
}

function triggerIllustrationUpload() {
  if (presentationGenerationBusy.value || !projectStore.currentProject || !visualIllustrationEnabled.value) return;
  illustrationFileInputRef.value?.click();
}

async function onIllustrationFileChange(event: Event) {
  const input = event.target as HTMLInputElement | null;
  const file = input?.files?.[0];
  if (input) input.value = '';
  const projectName = projectStore.currentProject;
  const targetNode = currentDialogueNode.value;
  const targetScene = sceneStore.currentScene as ArcScene | null;
  if (!file || !projectName || !targetNode || !targetScene || presentationGenerationBusy.value) return;
  illustrationUploading.value = true;
  try {
    const stillCurrent = await prepareImage();
    if (!stillCurrent || !stillCurrent()) return;
    const result = await uploadPresentationIllustration(projectName, file, {
      title: file.name,
      sceneName: targetScene.scene || '',
      nodeId: String(targetNode.id),
    });
    if (!result.asset?.id) throw new Error(t('nodeEditor.presentation.uploadInvalidResult'));
    if (!stillCurrent()) return;
    updateManifest(result.manifest);
    if (!await setDialoguePresentationValue('illustration', result.asset.id)) return;
    bus.emit('toast', { type: 'success', message: t('nodeEditor.presentation.uploadSuccess') });
  } catch (error: unknown) {
    bus.emit('toast', { type: 'error', message: presentationErrorMessage(error, t('nodeEditor.presentation.uploadFailed')) });
  } finally {
    illustrationUploading.value = false;
  }
}

async function generateIllustrationByAI() {
  if (presentationGenerationBusy.value) return;
  const projectName = projectStore.currentProject;
  const targetNode = currentDialogueNode.value;
  const targetScene = sceneStore.currentScene as ArcScene | null;
  if (!projectName || !targetNode || !targetScene) return;
  const prompt = illustrationPrompt.value.trim();
  const model = selectedImageModel.value;
  if (!prompt || !model) return;

  illustrationGenerating.value = true;
  const task = createStreamingTask('production', {
    target: 'visual-illustration',
    text: t('nodeEditor.presentation.generateIllustration'),
    progress: t('nodeEditor.presentation.generateIllustration'),
    canCancel: true,
    statsMode: 'elapsed',
  });
  try {
    task.throwIfAborted();
    const stillCurrent = await prepareImage();
    if (!stillCurrent || !stillCurrent()) return;
    const result = await generatePresentationIllustration(projectName, {
      prompt,
      title: targetNode.txt?.trim().slice(0, 18) || t('nodeEditor.presentation.generatedIllustrationTitle'),
      size: '1536x1024',
      platformId: Number(model.platform_id),
      modelId: Number(model.model_id),
      sceneName: targetScene.scene || '',
      nodeId: String(targetNode.id),
      context: sceneArtwork(targetScene, targetNode),
    }, task.signal);
    task.throwIfAborted();
    if (!result.asset?.id) throw new Error(t('nodeEditor.presentation.uploadInvalidResult'));
    if (!stillCurrent()) return;
    updateManifest(result.manifest);
    if (!await setDialoguePresentationValue('illustration', result.asset.id)) return;
    bus.emit('toast', { type: 'success', message: t('nodeEditor.presentation.generateSuccess') });
  } catch (error: unknown) {
    if (isAbortLikeError(error) || task.aborted) return;
    bus.emit('toast', { type: 'error', message: presentationErrorMessage(error, t('nodeEditor.presentation.generateFailed')) });
  } finally {
    task.dispose();
    illustrationGenerating.value = false;
  }
}

async function generateIllustrationConceptionByAI() {
  if (presentationGenerationBusy.value) return;
  const projectName = projectStore.currentProject;
  const targetNode = currentDialogueNode.value;
  const targetScene = sceneStore.currentScene as ArcScene | null;
  if (!projectName || !targetNode || !targetScene) return;

  illustrationConceptionGenerating.value = true;
  const task = createStreamingTask('production', {
    target: 'visual-conception',
    text: t('nodeEditor.presentation.generateIllustrationConception'),
    progress: t('nodeEditor.presentation.generateIllustrationConception'),
    canCancel: true,
    statsMode: 'elapsed',
  });
  try {
    task.throwIfAborted();
    const stillCurrent = captureTarget();
    const result = await generatePresentationIllustrationConception(projectName, {
      sceneName: targetScene.scene || '',
      nodeId: String(targetNode.id),
      context: sceneArtwork(targetScene, targetNode),
    }, task.signal);
    task.throwIfAborted();
    if (result.prompt && stillCurrent()) {
      illustrationPrompt.value = result.prompt;
      if (!await saveIllustrationPrompt()) return;
      bus.emit('toast', { type: 'success', message: t('nodeEditor.presentation.generateSuccess') });
    }
  } catch (error: unknown) {
    if (isAbortLikeError(error) || task.aborted) return;
    bus.emit('toast', { type: 'error', message: presentationErrorMessage(error, t('nodeEditor.presentation.generateFailed')) });
  } finally {
    task.dispose();
    illustrationConceptionGenerating.value = false;
  }
}

function refreshAssets(event:unknown) {
  if (!event || typeof event !== 'object' || !('projectName' in event) ||
      event.projectName !== projectStore.currentProject || isNovelMode.value) return;
  if ('manifest' in event && event.manifest && typeof event.manifest === 'object') {
    if (presentationManifest.value !== event.manifest) {
      localManifestRevision++;
      presentationManifest.value = event.manifest as PresentationManifest;
    }
  } else void loadPresentationManifest();
}
onMounted(() => {
  bus.on('presentation-manifest-updated', refreshAssets);
});
onBeforeUnmount(() => bus.off('presentation-manifest-updated', refreshAssets));
watch([() => projectStore.currentProject, isNovelMode], () => {
  presentationManifest.value = null;
  visualIllustrationEnabled.value = false;
  void loadPresentationManifest();
}, { immediate:true });
</script>

<style scoped>
.node-presentation-section {
  margin-top: 10px;
  width: 100%;
}

.presentation-section-title {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-weight: 600;
  font-size: var(--spark-fs-sm, 13px);
  color: var(--spark-text);
}

.presentation-content-stack {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 4px 0;
}
.illustration-shelf { min-width:0; line-height:1.65; overflow-wrap:anywhere; }
.picture-note { color:var(--spark-text-muted); line-height:1.6; overflow-wrap:anywhere; }
.illustration-shelf summary { color:var(--spark-revision-mark); cursor:pointer; padding:.4em 0; }
.illustration-shelf p { padding:.45em .8em; margin:.3em 0; background:linear-gradient(95deg,var(--spark-revision-wash),transparent); }

.presentation-field-group {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.field-label-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.field-label {
  font-size: var(--spark-fs-xs, 12px);
  font-weight: 500;
  color: var(--spark-text);
}

.field-sublabel {
  font-size: var(--spark-fs-2xs, 11px);
  color: var(--spark-text-muted);
  margin-bottom: 4px;
}

.field-hint-text {
  font-size: var(--spark-fs-2xs, 11px);
}

.background-preview-box {
  width: 100%;
  min-height: 2em;
  border-radius: 6px;
  overflow: hidden;
  background: rgba(0, 0, 0, 0.04);
  border: 1px dashed var(--spark-border);
  display: flex;
  align-items: center;
  justify-content: center;
}

.background-preview-box img {
  width: 100%;
  max-height: 128px;
  object-fit: contain;
}

.background-preview-placeholder {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  color: var(--spark-text-muted);
  font-size: var(--spark-fs-2xs, 11px);
}

.action-button-row {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 4px;
}

.paint-tools { border-top:1px solid var(--spark-revision-rule); min-width:0; }
.paint-tools summary { cursor:pointer; color:var(--spark-revision-mark); padding-block:.65em; }
.paint-tools summary svg { display:inline; vertical-align:middle; }
.paint-tools summary small { margin-inline-start:.5em; color:var(--spark-text-muted); }
.paint-tools[open] { padding-inline:.5em; background:linear-gradient(110deg,var(--spark-revision-wash),transparent 85%); }
@media(prefers-reduced-motion:no-preference) {
  .paint-tools[open] > div { animation:ink-open .2s ease-out; }
  @keyframes ink-open { from { opacity:.3; transform:translateY(3px); } }
}

.participants-box {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
</style>
