package com.crazymotives.mixin;

import com.crazymotives.speed.SpeedPipeline;
import com.crazymotives.speed.TieredMinecart;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.vehicle.minecart.AbstractMinecart;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/**
 * Applies the mod's {@link SpeedPipeline} to <em>every</em> vanilla minecart, so
 * track bonuses (high-speed rail, ballast) work for plain carts too.
 *
 * <p>Carts implementing {@link TieredMinecart} run the pipeline themselves in
 * their own {@code getMaxSpeed} override and are skipped here - otherwise the
 * track bonus would be applied twice.
 */
@Mixin(AbstractMinecart.class)
public abstract class AbstractMinecartSpeedMixin {

	@Inject(method = "getMaxSpeed", at = @At("RETURN"), cancellable = true)
	private void crazymotives$speedPipeline(ServerLevel level, CallbackInfoReturnable<Double> cir) {
		AbstractMinecart cart = (AbstractMinecart) (Object) this;
		if (cart instanceof TieredMinecart) {
			return;
		}

		double vanillaBase = cir.getReturnValue();
		double modified = SpeedPipeline.maxSpeedFor(cart, level, vanillaBase);
		if (modified != vanillaBase) {
			cir.setReturnValue(modified);
		}
	}
}
