# GCOM-C可視光RGB表示プロンプト

```text
添付したGCOM-C/SGLIの可視光3チャンネルを自然色RGBとして表示してください。

割り当て:
- R = VN08（673.5 nm）
- G = VN05（530 nm）
- B = VN03（443 nm）

最初にCRS、transform、bounds、shape、解像度、scale、offset、NoDataを比較してください。
グリッドが一致しない場合は合成せず、不一致の項目を示してください。
保存値をメタデータに従って反射率へ変換し、共通の無効画素をマスクしてください。
表示用コピーだけを各チャンネル2〜98パーセンタイルで伸張し、RGB順に積み重ねてください。

`gcomc_rgb_preview.png`を保存し、図のタイトルに
「GCOM-C/SGLI natural color: R=VN08, G=VN05, B=VN03」と記載してください。
Zennへ掲載するときは、画像直後のキャプションに出典と「© JAXA」を記載してください。
表示用に伸張した値は、後のNDVI算出に使用しないでください。
```
