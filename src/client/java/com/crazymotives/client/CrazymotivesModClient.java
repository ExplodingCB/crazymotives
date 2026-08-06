package com.crazymotives.client;

import com.crazymotives.ModEntities;
import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.fabric.api.client.rendering.v1.EntityRendererRegistry;

@SuppressWarnings("deprecation") // EntityRendererRegistry.register is the supported API in 26.2 (vanilla's register is private)
public final class CrazymotivesModClient implements ClientModInitializer {
	@Override
	public void onInitializeClient() {
		EntityRendererRegistry.register(ModEntities.GOLDEN_MINECART, GoldenMinecartRenderer::new);
	}
}
