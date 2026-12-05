// Several words at once (tags): typed or picked from suggestions, each removable.
import { TagsInput, type TagsInputProps } from '@mantine/core';

export const TagsField = (p: Omit<TagsInputProps, 'onChange'> & { onChange: (v: string[]) => void }) =>
  <TagsInput clearable splitChars={[',']} acceptValueOnBlur limit={30} {...p} onChange={p.onChange} />;
