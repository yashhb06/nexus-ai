export const SUGGESTIONS = [
  "What is the work-from-home policy?",
  "How many leave days do I have remaining?",
  "Show my assigned IT assets.",
  "What is the laptop replacement policy?",
  "Help me create an IT support ticket.",
];

const KEY = "nexus.question";

/**
 * Pass a question to the assistant page. It isn't put in the URL, because then a link from
 * anywhere could send a message (even "Confirm") as the signed-in employee.
 */
export function handOffQuestion(question: string) {
  sessionStorage.setItem(KEY, question);
}

export function takeQuestion(): string | null {
  const question = sessionStorage.getItem(KEY);
  sessionStorage.removeItem(KEY);
  return question;
}
