// The app's components, by level (atomic design): atoms (one control or piece of text), molecules (a few
// atoms working as one: a form row, a picker), organisms (whole sections: a window, a form section, the
// context menu), templates (page layouts). The views in features/ are the pages: data and wiring, built
// from these, never from Mantine's controls directly (eslint holds that).
export * from './atoms';
export * from './molecules';
export * from './organisms';
export * from './templates';
export { toast, toastCounted, toastError, copy, copyPicture, working } from './notify';
export { usePhone, useSideways, isPhone, isTouch, PHONE, TOUCH } from './phone';
export { useIdle } from './idle';
export { dragGhost } from './dragGhost';
