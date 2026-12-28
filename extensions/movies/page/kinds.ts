// What a movie is made with, by kind: who is in it, where it happens, and the things that must look the same in every
// scene. The video model is given all three the same way (a picture and a name). To somebody writing a movie they are
// three different things, each with a list of its own.
export type Is = 'person' | 'place' | 'thing';

export interface Kind {
  title: string;      // its list's heading
  hint: string;       // under the heading, while the list is empty
  one: string;        // one of them without a name: Person 2
  nobody: string;     // one of them, in a label, before it has a name
  what: string[];     // what one can be, to choose from or type
  asked: string;      // over the window that takes them from a picture
  add: string;        // the button that adds them, and the window that chooses their pictures
}

export const KINDS: Record<Is, Kind> = {
  person: { title: 'Cast', hint: 'Who is in the story: people and animals, by the names the story gives them.', one: 'Person', nobody: 'somebody',
    what: ['woman', 'man', 'girl', 'boy', 'person', 'dog', 'cat'], asked: 'Who is in the picture?', add: 'Add to the cast' },
  place: { title: 'Places', hint: 'Where the story happens. A place with a picture looks the same in every scene.', one: 'Place', nobody: 'a place',
    what: ['room', 'kitchen', 'hallway', 'cafe', 'street', 'house', 'garden', 'beach'], asked: 'Which place is in the picture?', add: 'Add to the places' },
  thing: { title: 'Things', hint: 'What must look the same in every scene: a car, a letter, a ring.', one: 'Thing', nobody: 'a thing',
    what: ['car', 'bicycle', 'letter', 'ring', 'bag', 'object'], asked: 'What is in the picture?', add: 'Add to the things' },
};
export const ALL: Is[] = ['person', 'place', 'thing'];
