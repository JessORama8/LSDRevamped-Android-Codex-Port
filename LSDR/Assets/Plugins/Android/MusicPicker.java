package com.jess.lsdrmobile;

import android.app.Activity;
import android.app.Fragment;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import java.io.*;
import java.util.*;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

// The platform file picker grants read access to one document, without storage permissions.
public final class MusicPicker extends Fragment {
    private static final int REQUEST = 385;
    private static volatile String state = "";
    public static String status() { return state; }

    public static synchronized void open(final Activity activity, final String root, final String allowed) {
        if (state.startsWith("busy")) return;
        state = "busy";
        activity.runOnUiThread(() -> {
            try {
                MusicPicker picker = new MusicPicker();
                Bundle args = new Bundle();
                args.putString("root", root);
                args.putString("allowed", allowed);
                picker.setArguments(args);
                activity.getFragmentManager().beginTransaction().add(picker, "lsdrMusic").commitNow();
                Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT);
                intent.addCategory(Intent.CATEGORY_OPENABLE);
                intent.setType("*/*");
                picker.startActivityForResult(intent, REQUEST);
            } catch (RuntimeException ex) {
                state = "Could not open file picker";
            }
        });
    }

    @Override public void onActivityResult(int request, int result, Intent data) {
        if (request != REQUEST) return;
        Activity activity = getActivity();
        final Uri uri = data == null ? null : data.getData();
        if (result != Activity.RESULT_OK || uri == null || activity == null
                || !"content".equals(uri.getScheme())) {
            state = "Import canceled";
        } else {
            final File root = new File(getArguments().getString("root"));
            final String allowed = getArguments().getString("allowed");
            final android.content.ContentResolver resolver = activity.getApplicationContext().getContentResolver();
            state = "busy 0/655";
            new Thread(() -> {
                try (InputStream input = resolver.openInputStream(uri)) {
                    if (input == null) throw new IOException();
                    install(root, allowed, input);
                    state = "ok";
                } catch (IOException | RuntimeException ex) {
                    state = "Check the music ZIP and free space";
                }
            }, "LSDR music import").start();
        }
        if (isAdded()) getFragmentManager().beginTransaction().remove(this).commitAllowingStateLoss();
    }

    // Only fixed local IDs from the build index can become output filenames.
    static void install(File root, String allowed, InputStream input) throws IOException {
        Set<String> expected = new HashSet<>(Arrays.asList(allowed.split(",")));
        if (expected.size() != 655) throw new IOException();
        File live = new File(root, "lsdr-music"), next = new File(root, "lsdr-music-next");
        File old = new File(root, "lsdr-music-old");
        if (!live.exists() && old.exists() && !old.renameTo(live)) throw new IOException();
        clear(next);
        if (!next.mkdirs()) throw new IOException();
        try {
            byte[] block = new byte[65536];
            long total = 0;
            try (ZipInputStream zip = new ZipInputStream(new BufferedInputStream(input))) {
                ZipEntry entry;
                while ((entry = zip.getNextEntry()) != null) {
                    String name = entry.getName();
                    if (!name.matches("[0-9a-f]{32}\\.ogg") || !expected.remove(name)
                            || entry.getMethod() != ZipEntry.STORED || entry.getSize() < 64
                            || entry.getSize() > 32L*1024*1024) throw new IOException();
                    total += entry.getSize();
                    if (total > 480L*1024*1024) throw new IOException();
                    try (OutputStream out = new BufferedOutputStream(new FileOutputStream(new File(next, name)))) {
                        byte[] header = new byte[35];
                        new DataInputStream(zip).readFully(header);
                        if (header[0]!='O' || header[1]!='g' || header[2]!='g' || header[3]!='S'
                                || header[28]!=1 || header[29]!='v' || header[30]!='o' || header[31]!='r'
                                || header[32]!='b' || header[33]!='i' || header[34]!='s') throw new IOException();
                        out.write(header);
                        int n;
                        while ((n = zip.read(block)) != -1) out.write(block, 0, n);
                    }
                    zip.closeEntry();
                    state = "busy " + (655 - expected.size()) + "/655";
                }
            }
            if (!expected.isEmpty()) throw new IOException();
            clear(old);
            if (live.exists() && !live.renameTo(old)) throw new IOException();
            if (!next.renameTo(live)) {
                if (old.exists()) old.renameTo(live);
                throw new IOException();
            }
            clear(old);
        } finally { clear(next); }
    }

    private static void clear(File folder) {
        File[] list = folder.listFiles();
        if (list == null) return;
        for (File f : list) if (f.getName().matches("[0-9a-f]{32}\\.ogg")) f.delete();
        folder.delete();
    }
}
