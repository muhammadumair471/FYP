import React from "react";
import { Image, View, Text, Linking } from "react-native";
import * as Picker from "expo-image-picker";
import { ImageManipulator, SaveFormat } from "expo-image-manipulator";
import { File } from "expo-file-system";
import { randomUUID } from "expo-crypto";
import { validatePhoto } from "./market.mjs";
import { Button, s } from "./ui";

export async function pickPhoto(camera) {
  if (camera) {
    const permission = await Picker.requestCameraPermissionsAsync();
    if (!permission.granted)
      throw Error(
        "Camera access denied. Use Gallery or allow access in app settings.",
      );
  }
  const options = { mediaTypes: ["images"], exif: false, allowsEditing: false };
  const result = await (camera
    ? Picker.launchCameraAsync(options)
    : Picker.launchImageLibraryAsync(options));
  if (result.canceled) return;
  const asset = result.assets[0];
  if (!asset?.uri || asset.type === "video") throw Error("Select an image.");
  let output;
  try {
    const ctx = ImageManipulator.manipulate(asset.uri);
    if (Math.max(asset.width, asset.height) > 1800)
      ctx.resize(
        asset.width >= asset.height ? { width: 1800 } : { height: 1800 },
      );
    const image = await ctx.renderAsync();
    output = await image.saveAsync({ format: SaveFormat.JPEG, compress: 0.82 });
  } catch {
    throw Error("Unable to prepare this photo. Try another image.");
  }
  validatePhoto({ ...output, size: new File(output.uri).size });
  const key = randomUUID();
  return {
    key,
    file: {
      uri: output.uri,
      type: "image/jpeg",
      name: "shipment-" + key + ".jpg",
    },
  };
}
export function Photos({ photos, set, busy, run, error, existing = 0 }) {
  async function add(camera) {
    const item = await pickPhoto(camera);
    if (item)
      set((list) => (list.length + existing >= 5 ? list : [...list, item]));
  }
  return (
    <View style={{ gap: 10 }}>
      <Text style={s.heading}>
        Private photos · {photos.length + existing}/5
      </Text>
      <Text style={s.sub}>
        Optional. Only you can view these shipment photos.
      </Text>
      {existing > 0 && <Text style={s.sub}>{existing} already uploaded</Text>}
      {photos.map((p, i) => (
        <View key={p.key} style={s.row}>
          <Image
            source={{ uri: p.file.uri }}
            style={{ height: 74, width: 92, borderRadius: 12 }}
            accessible
            accessibilityLabel={"Shipment photo " + (i + 1)}
          />
          {p.saved ? (
            <Text style={s.tag}>Uploaded</Text>
          ) : (
            <Button
              quiet
              disabled={busy}
              label={"Remove photo " + (i + 1)}
              onPress={() => set((list) => list.filter((x) => x.key !== p.key))}
            >
              Remove
            </Button>
          )}
        </View>
      ))}
      {photos.length + existing < 5 && (
        <View style={s.row}>
          <Button quiet disabled={busy} onPress={() => run(() => add(false))}>
            Gallery
          </Button>
          <Button quiet disabled={busy} onPress={() => run(() => add(true))}>
            Camera
          </Button>
        </View>
      )}
      {error.startsWith("Camera access") && (
        <Button quiet onPress={() => run(() => Linking.openSettings())}>
          Open settings
        </Button>
      )}
    </View>
  );
}
