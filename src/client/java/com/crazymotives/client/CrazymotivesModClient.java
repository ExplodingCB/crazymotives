package com.crazymotives.client;

import com.crazymotives.ModEntities;
import com.crazymotives.cart.ModCarts;
import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.fabric.api.client.rendering.v1.EntityRendererRegistry;
import net.minecraft.resources.Identifier;

@SuppressWarnings("deprecation") // EntityRendererRegistry.register is the supported API in 26.2 (vanilla's register is private)
public final class CrazymotivesModClient implements ClientModInitializer {
	private static final String MOD_ID = "crazymotives";

	@Override
	public void onInitializeClient() {
		EntityRendererRegistry.register(ModEntities.GOLDEN_MINECART, GoldenMinecartRenderer::new);

		EntityRendererRegistry.register(ModCarts.WOODEN_MINECART,
				ctx -> new TieredMinecartRenderer(ctx,
						Identifier.fromNamespaceAndPath(MOD_ID, "textures/entity/minecart/wooden_minecart.png")));
		EntityRendererRegistry.register(ModCarts.DIAMOND_MINECART,
				ctx -> new TieredMinecartRenderer(ctx,
						Identifier.fromNamespaceAndPath(MOD_ID, "textures/entity/minecart/diamond_minecart.png")));
		EntityRendererRegistry.register(ModCarts.NETHERITE_MINECART,
				ctx -> new TieredMinecartRenderer(ctx,
						Identifier.fromNamespaceAndPath(MOD_ID, "textures/entity/minecart/netherite_minecart.png")));
	}
}
