package com.crazymotives.client;

import com.crazymotives.config.CrazymotivesConfig;
import com.terraformersmc.modmenu.api.ConfigScreenFactory;
import com.terraformersmc.modmenu.api.ModMenuApi;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.components.StringWidget;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.network.chat.Component;

/**
 * Mod Menu integration: adds the config button next to Crazymotives in the mod list.
 *
 * <p>Only Mod Menu reads the "modmenu" entrypoint, so this class is never loaded
 * when Mod Menu isn't installed - hence the compile-only dependency.
 *
 * <p>Built purely from widgets: 26.2 replaced immediate-mode GUI drawing with an
 * extract/render-state pipeline, so there is no {@code render(GuiGraphics, ...)}
 * to override any more.
 */
public class CrazymotivesModMenu implements ModMenuApi {

	@Override
	public ConfigScreenFactory<?> getModConfigScreenFactory() {
		return ConfigScreen::new;
	}

	/** Read-only view of config/crazymotives.json. */
	public static class ConfigScreen extends Screen {
		private final Screen parent;

		public ConfigScreen(Screen parent) {
			super(Component.literal("Crazymotives"));
			this.parent = parent;
		}

		@Override
		protected void init() {
			CrazymotivesConfig cfg = CrazymotivesConfig.get();
			String[] lines = {
					"Golden minecart: " + cfg.goldenMinecartMultiplier + "x",
					"High-speed rail: " + cfg.highSpeedRailMultiplier + "x",
					"Ballast: " + cfg.ballastOneLayerMultiplier + "x (1 layer), "
							+ cfg.ballastTwoLayersMultiplier + "x (2 layers)",
					"Speed ceiling: " + cfg.maxBlocksPerTick + " blocks/tick",
					"Modern movement: " + (cfg.forceNewMovement ? "on" : "off"),
					"",
					"Cart ceilings: wooden 1.0 | golden 4.0 | diamond 6.0 | netherite 8.0",
					"",
					"Edit config/crazymotives.json and restart to change these.",
			};

			int y = 34;
			for (String line : lines) {
				if (!line.isEmpty()) {
					StringWidget widget = new StringWidget(Component.literal(line), this.font);
					widget.setPosition(this.width / 2 - widget.getWidth() / 2, y);
					this.addRenderableWidget(widget);
				}
				y += 14;
			}

			this.addRenderableWidget(Button.builder(Component.translatable("gui.done"), b -> this.onClose())
					.bounds(this.width / 2 - 100, this.height - 30, 200, 20)
					.build());
		}

		@Override
		public void onClose() {
			if (this.minecraft != null) {
				this.minecraft.setScreenAndShow(this.parent);
			}
		}
	}
}
