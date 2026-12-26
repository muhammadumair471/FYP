import React, { useState } from "react";
import {
  View,
  Text,
  TextInput,
  Pressable,
  StyleSheet,
  Modal,
  FlatList,
  KeyboardAvoidingView,
  Platform,
  ScrollView,
} from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";

export const s = StyleSheet.create({
  page: { flex: 1, backgroundColor: "#f2f6f7" },
  body: {
    padding: 19,
    gap: 15,
    paddingBottom: 44,
    width: "100%",
    maxWidth: 700,
    alignSelf: "center",
  },
  header: {
    backgroundColor: "#0b2b39",
    paddingHorizontal: 20,
    paddingVertical: 17,
    gap: 5,
  },
  row: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 8,
    flexWrap: "wrap",
  },
  title: {
    fontSize: 27,
    fontWeight: "800",
    color: "#102d3d",
    letterSpacing: -0.8,
  },
  heading: { fontSize: 18, fontWeight: "700", color: "#102d3d" },
  sub: { fontSize: 15, lineHeight: 22, color: "#496171" },
  brand: { fontWeight: "900", color: "white", fontSize: 21 },
  light: { color: "#adf0d4", fontWeight: "700", fontSize: 15 },
  tag: {
    color: "#00694c",
    fontWeight: "800",
    fontSize: 13,
    textTransform: "uppercase",
    letterSpacing: 1,
  },
  card: {
    backgroundColor: "white",
    borderRadius: 18,
    padding: 18,
    gap: 10,
    borderColor: "#dce6ea",
    borderWidth: 1,
  },
  label: { fontSize: 14, fontWeight: "700", color: "#193744", marginBottom: 6 },
  input: {
    backgroundColor: "white",
    padding: 13,
    borderRadius: 12,
    borderWidth: 1,
    borderColor: "#c1d2da",
    color: "#112f3b",
    minHeight: 48,
    fontSize: 16,
  },
  btn: {
    backgroundColor: "#007655",
    minHeight: 48,
    minWidth: 48,
    paddingHorizontal: 15,
    paddingVertical: 12,
    borderRadius: 12,
    justifyContent: "center",
    alignItems: "center",
  },
  btnText: { color: "white", fontWeight: "700", fontSize: 15 },
  quiet: { backgroundColor: "#dff2ec" },
  error: {
    color: "#9a2526",
    padding: 12,
    backgroundColor: "#ffedec",
    borderRadius: 12,
  },
  tabs: {
    flexDirection: "row",
    backgroundColor: "white",
    borderTopWidth: 1,
    borderTopColor: "#dee8ea",
    padding: 6,
    gap: 3,
  },
});
export function Button({
  label,
  selected,
  children,
  onPress,
  quiet,
  disabled,
  style,
}) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={label}
      accessibilityState={{ disabled: !!disabled, selected }}
      disabled={disabled}
      onPress={onPress}
      style={({ pressed }) => [
        s.btn,
        quiet && s.quiet,
        style,
        (pressed || disabled) && { opacity: 0.55 },
      ]}
    >
      <Text style={[s.btnText, quiet && { color: "#006347" }]}>{children}</Text>
    </Pressable>
  );
}
export const ErrorText = ({ value }) =>
  value ? (
    <Text
      accessibilityLiveRegion="assertive"
      accessibilityRole="alert"
      style={s.error}
    >
      {value}
    </Text>
  ) : null;
export function Field({ title, ...props }) {
  return (
    <View>
      <Text style={s.label}>{title}</Text>
      <TextInput
        accessibilityLabel={title}
        autoCapitalize="none"
        placeholderTextColor="#677d87"
        style={s.input}
        {...props}
      />
    </View>
  );
}
export function Choice({ title, options, value, onChange }) {
  const [open, set] = useState(false);
  return (
    <View>
      <Text style={s.label}>{title}</Text>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={
          title + ", " + (options.find(([k]) => value === k)?.[1] || "Choose")
        }
        onPress={() => set(true)}
      >
        <Text style={s.input}>
          {options.find(([k]) => value === k)?.[1] || "Choose…"} ▾
        </Text>
      </Pressable>
      <Modal
        visible={open}
        animationType="slide"
        onRequestClose={() => set(false)}
      >
        <SafeAreaView style={s.page}>
          <View style={[s.body, { flex: 1 }]}>
            <Text style={s.title}>{title}</Text>
            <FlatList
              data={options}
              keyExtractor={(o) => o[0]}
              ListEmptyComponent={<Text>No options available</Text>}
              renderItem={({ item }) => (
                <Button
                  style={{ marginBottom: 8 }}
                  quiet={item[0] !== value}
                  onPress={() => {
                    onChange(item[0]);
                    set(false);
                  }}
                >
                  {item[1]}
                </Button>
              )}
            />
            <Button quiet onPress={() => set(false)}>
              Cancel
            </Button>
          </View>
        </SafeAreaView>
      </Modal>
    </View>
  );
}
export function Page({ children }) {
  return (
    <KeyboardAvoidingView
      style={{ flex: 1 }}
      behavior={Platform.OS === "ios" ? "padding" : "height"}
    >
      <ScrollView
        keyboardShouldPersistTaps="handled"
        contentContainerStyle={s.body}
      >
        {children}
      </ScrollView>
    </KeyboardAvoidingView>
  );
}
export function useTask() {
  const [busy, wait] = useState(false),
    [error, set] = useState("");
  async function run(fn) {
    if (busy) return;
    wait(true);
    set("");
    try {
      await fn();
    } catch (e) {
      set(e.message);
    } finally {
      wait(false);
    }
  }
  return { busy, error, run };
}
