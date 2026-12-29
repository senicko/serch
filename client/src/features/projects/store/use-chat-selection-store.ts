import { create } from "zustand";

interface ChatSelectionState {
  selectedChatIds: string[];
  /** The chat from which a range starts. */
  anchorChatId: string | undefined;
  /** Clears the selection and starts the next range at a chat. */
  startAt(chatId: string): void;
  /**
   * Selects every chat between the anchor and another chat, instead of the chats selected before.
   *
   * @param listedChatIds The chats of the list that contains the chat, in their order.
   * @param defaultAnchorId The anchor to use if there is none in this list.
   */
  selectRangeTo(
    chatId: string,
    listedChatIds: string[],
    defaultAnchorId?: string
  ): void;
  clearSelection(): void;
}

/** The chats that are selected in the sidebar, which belong to one project. */
export const useChatSelectionStore = create<ChatSelectionState>()((set) => ({
  selectedChatIds: [],
  anchorChatId: undefined,
  startAt: (chatId) => set({ selectedChatIds: [], anchorChatId: chatId }),
  selectRangeTo: (chatId, listedChatIds, defaultAnchorId = chatId) =>
    set(({ anchorChatId }) => {
      const nextAnchorId =
        anchorChatId && listedChatIds.includes(anchorChatId)
          ? anchorChatId
          : defaultAnchorId;
      const anchorIndex = listedChatIds.indexOf(nextAnchorId);
      const chatIndex = listedChatIds.indexOf(chatId);

      return {
        anchorChatId: nextAnchorId,
        selectedChatIds: listedChatIds.slice(
          Math.min(anchorIndex, chatIndex),
          Math.max(anchorIndex, chatIndex) + 1
        ),
      };
    }),
  clearSelection: () => set({ selectedChatIds: [] }),
}));
